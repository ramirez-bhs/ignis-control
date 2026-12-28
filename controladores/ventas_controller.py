import uuid
from datetime import datetime
from database.database import get_connection

DEFAULT_USER_ID = "local-user-1"

def registrar_venta(
    clienta_id: str | None,
    items: list[dict],
    abono_inicial: float = 0.0,
    notas: str = "",
):
    """
    items: lista de dicts con {"producto_id", "cantidad", "precio_unitario", "costo_unitario"}
    """
    venta_id = str(uuid.uuid4())
    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total_venta = sum(item["cantidad"] * item["precio_unitario"] for item in items)
    total_costo = sum(item["cantidad"] * item["costo_unitario"] for item in items)
    abono_inicial = max(0.0, min(float(abono_inicial or 0.0), total_venta))
    estado = "pagada" if abono_inicial >= total_venta and total_venta > 0 else "pendiente"

    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. Insertar la venta principal (con total_costo y notas)
        cursor.execute("""
            INSERT INTO ventas (id, user_id, clienta_id, total_venta, total_costo, estado, fecha, notas)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (venta_id, DEFAULT_USER_ID, clienta_id, total_venta, total_costo, estado, fecha_actual, (notas or "").strip()))

        # 2. Insertar en 'venta_detalle' (id es AUTOINCREMENT) y descontar del stock
        for item in items:
            cursor.execute("""
                INSERT INTO venta_detalle (venta_id, producto_id, cantidad, precio_unitario, costo_unitario)
                VALUES (?, ?, ?, ?, ?)
            """, (
                venta_id,
                item["producto_id"],
                item["cantidad"],
                item["precio_unitario"],
                item["costo_unitario"],
            ))
            cursor.execute("""
                UPDATE productos
                SET stock = MAX(0, stock - ?)
                WHERE id = ? AND user_id = ?
            """, (item["cantidad"], item["producto_id"], DEFAULT_USER_ID))

        # 3. Si dejó enganche/abono inicial y hay clienta, registrar en 'abonos' (con user_id)
        if abono_inicial > 0 and clienta_id:
            abono_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO abonos (id, user_id, venta_id, clienta_id, monto, fecha)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (abono_id, DEFAULT_USER_ID, venta_id, clienta_id, abono_inicial, fecha_actual))

        conn.commit()
    return venta_id

def registrar_abono(venta_id: str, clienta_id: str | None, monto: float, metodo_pago: str = "efectivo"):
    if monto <= 0 or not clienta_id:
        return False

    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT total_venta FROM ventas WHERE id = ? AND user_id = ?", (venta_id, DEFAULT_USER_ID))
        venta = cursor.fetchone()
        if not venta:
            return False

        cursor.execute("SELECT COALESCE(SUM(monto), 0) FROM abonos WHERE venta_id = ?", (venta_id,))
        abonado = cursor.fetchone()[0]
        restante = max(0.0, venta["total_venta"] - abonado)
        monto_real = min(float(monto), restante)

        if monto_real <= 0:
            return False

        abono_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO abonos (id, user_id, venta_id, clienta_id, monto, fecha)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (abono_id, DEFAULT_USER_ID, venta_id, clienta_id, monto_real, fecha_actual))

        # Si ya cubrió el total, marcar venta como pagada
        if abonado + monto_real >= venta["total_venta"] - 0.01:
            cursor.execute("UPDATE ventas SET estado = 'pagada' WHERE id = ?", (venta_id,))

        conn.commit()
    return True

def obtener_ventas(filtro_estado: str | None = None):
    with get_connection() as conn:
        cursor = conn.cursor()
        query = """
            SELECT
                v.*,
                COALESCE(c.nombre || ' ' || COALESCE(c.apellidos, ''), 'Venta mostrador') AS clienta_nombre,
                c.apodo AS clienta_apodo,
                COALESCE((SELECT SUM(a.monto) FROM abonos a WHERE a.venta_id = v.id), 0) AS total_abonado
            FROM ventas v
            LEFT JOIN clientas c ON v.clienta_id = c.id
            WHERE v.user_id = ?
        """
        params = [DEFAULT_USER_ID]

        if filtro_estado in ("pendiente", "pagada"):
            query += " AND v.estado = ?"
            params.append(filtro_estado)

        query += " ORDER BY v.fecha DESC"
        cursor.execute(query, params)

        resultados = []
        for row in cursor.fetchall():
            item = dict(row)
            item["saldo_restante"] = max(0.0, item["total_venta"] - item["total_abonado"])
            resultados.append(item)
        return resultados

def obtener_detalle_ventas_clienta(clienta_id: str | None):
    """Devuelve todas las ventas de una clienta con sus productos, marcas y abonos."""
    with get_connection() as conn:
        cursor = conn.cursor()

        if clienta_id:
            cursor.execute("""
                SELECT v.*, COALESCE((SELECT SUM(a.monto) FROM abonos a WHERE a.venta_id = v.id), 0) AS total_abonado
                FROM ventas v
                WHERE v.user_id = ? AND v.clienta_id = ?
                ORDER BY v.fecha DESC
            """, (DEFAULT_USER_ID, clienta_id))
        else:
            cursor.execute("""
                SELECT v.*, 0 AS total_abonado
                FROM ventas v
                WHERE v.user_id = ? AND v.clienta_id IS NULL
                ORDER BY v.fecha DESC
            """, (DEFAULT_USER_ID,))

        ventas = []
        for row in cursor.fetchall():
            v = dict(row)
            v["saldo_restante"] = max(0.0, v["total_venta"] - v["total_abonado"])

            # Productos y marcas de esta venta
            cursor.execute("""
                SELECT
                    d.cantidad,
                    d.precio_unitario,
                    COALESCE(p.nombre, 'Producto eliminado') AS producto_nombre,
                    COALESCE(m.nombre, 'Sin marca') AS marca_nombre
                FROM venta_detalle d
                LEFT JOIN productos p ON d.producto_id = p.id
                LEFT JOIN marcas m ON p.marca_id = m.id
                WHERE d.venta_id = ?
            """, (v["id"],))
            v["items"] = [dict(r) for r in cursor.fetchall()]

            # Abonos registrados en esta venta
            cursor.execute("""
                SELECT monto, fecha
                FROM abonos
                WHERE venta_id = ?
                ORDER BY fecha DESC
            """, (v["id"],))
            v["abonos"] = [dict(r) for r in cursor.fetchall()]

            ventas.append(v)

        return ventas