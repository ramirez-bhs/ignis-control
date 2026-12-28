from datetime import datetime
from database.database import get_connection

DEFAULT_USER_ID = "local-user-1"

def obtener_resumen():
    mes_actual = datetime.now().strftime("%Y-%m")  # Ej. '2026-12'

    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. Totales históricos de ventas y ganancia
        cursor.execute("""
            SELECT
                COALESCE(SUM(total_venta), 0) AS total_vendido,
                COALESCE(SUM(total_costo), 0) AS total_costo,
                COUNT(*) AS num_ventas
            FROM ventas
            WHERE user_id = ?
        """, (DEFAULT_USER_ID,))
        v_total = cursor.fetchone()
        total_vendido = float(v_total["total_vendido"])
        ganancia_estimada = max(0.0, total_vendido - float(v_total["total_costo"]))
        num_ventas = int(v_total["num_ventas"])

        # 2. Ventas y ganancia del mes actual
        cursor.execute("""
            SELECT
                COALESCE(SUM(total_venta), 0) AS vendido_mes,
                COALESCE(SUM(total_costo), 0) AS costo_mes
            FROM ventas
            WHERE user_id = ? AND strftime('%Y-%m', fecha) = ?
        """, (DEFAULT_USER_ID, mes_actual))
        v_mes = cursor.fetchone()
        vendido_mes = float(v_mes["vendido_mes"])
        ganancia_mes = max(0.0, vendido_mes - float(v_mes["costo_mes"]))

        # 3. Total ya cobrado (abonos registrados + ventas mostrador pagadas sin clienta)
        cursor.execute("""
            SELECT COALESCE(SUM(monto), 0) AS total_abonos
            FROM abonos
            WHERE user_id = ?
        """, (DEFAULT_USER_ID,))
        total_abonos = float(cursor.fetchone()["total_abonos"])

        cursor.execute("""
            SELECT COALESCE(SUM(total_venta), 0) AS mostrador_pagado
            FROM ventas
            WHERE user_id = ? AND clienta_id IS NULL AND estado = 'pagada'
        """, (DEFAULT_USER_ID,))
        mostrador_pagado = float(cursor.fetchone()["mostrador_pagado"])

        total_cobrado = total_abonos + mostrador_pagado

        # 4. Por cobrar (saldo de ventas pendientes)
        cursor.execute("""
            SELECT
                COALESCE(SUM(v.total_venta), 0) AS total_pendiente,
                COALESCE(SUM((SELECT COALESCE(SUM(a.monto), 0) FROM abonos a WHERE a.venta_id = v.id)), 0) AS abonado_pendiente
            FROM ventas v
            WHERE v.user_id = ? AND v.estado = 'pendiente'
        """, (DEFAULT_USER_ID,))
        pend = cursor.fetchone()
        por_cobrar = max(0.0, float(pend["total_pendiente"]) - float(pend["abonado_pendiente"]))

        # 5. Valor actual de tu inventario (stock activo)
        cursor.execute("""
            SELECT
                COALESCE(SUM(stock * costo), 0) AS inversion_stock,
                COALESCE(SUM(stock * precio_venta), 0) AS valor_venta_stock,
                COALESCE(SUM(stock), 0) AS total_piezas
            FROM productos
            WHERE user_id = ? AND activo = 1
        """, (DEFAULT_USER_ID,))
        inv = cursor.fetchone()

        # 6. Top 5 clientas con saldo pendiente
        cursor.execute("""
            SELECT * FROM (
                SELECT
                    c.nombre,
                    COALESCE(c.apellidos, '') AS apellidos,
                    COALESCE(c.apodo, '') AS apodo,
                    (
                        COALESCE((SELECT SUM(v.total_venta) FROM ventas v WHERE v.clienta_id = c.id AND v.estado = 'pendiente'), 0)
                        -
                        COALESCE((SELECT SUM(a.monto) FROM abonos a JOIN ventas v ON a.venta_id = v.id WHERE v.clienta_id = c.id AND v.estado = 'pendiente'), 0)
                    ) AS saldo
                FROM clientas c
                WHERE c.user_id = ? AND COALESCE(c.activo, 1) = 1
            )
            WHERE saldo > 0
            ORDER BY saldo DESC
            LIMIT 5
        """, (DEFAULT_USER_ID,))
        deudoras = [dict(r) for r in cursor.fetchall()]

        # 7. Productos por agotarse (stock <= 2)
        cursor.execute("""
            SELECT nombre, stock
            FROM productos
            WHERE user_id = ? AND activo = 1 AND stock <= 2
            ORDER BY stock ASC, LOWER(nombre) ASC
            LIMIT 5
        """, (DEFAULT_USER_ID,))
        bajo_stock = [dict(r) for r in cursor.fetchall()]

        return {
            "total_vendido": total_vendido,
            "ganancia_estimada": ganancia_estimada,
            "num_ventas": num_ventas,
            "vendido_mes": vendido_mes,
            "ganancia_mes": ganancia_mes,
            "total_cobrado": total_cobrado,
            "por_cobrar": por_cobrar,
            "inversion_stock": float(inv["inversion_stock"]),
            "valor_venta_stock": float(inv["valor_venta_stock"]),
            "total_piezas": int(inv["total_piezas"]),
            "deudoras": deudoras,
            "bajo_stock": bajo_stock,
        }
        
def obtener_todas_deudoras():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM (
                SELECT
                    c.id,
                    c.nombre,
                    COALESCE(c.apellidos, '') AS apellidos,
                    COALESCE(c.apodo, '') AS apodo,
                    COALESCE(c.telefono, '') AS telefono,
                    (
                        COALESCE((SELECT SUM(v.total_venta) FROM ventas v WHERE v.clienta_id = c.id AND v.estado = 'pendiente'), 0)
                        -
                        COALESCE((SELECT SUM(a.monto) FROM abonos a JOIN ventas v ON a.venta_id = v.id WHERE v.clienta_id = c.id AND v.estado = 'pendiente'), 0)
                    ) AS saldo
                FROM clientas c
                WHERE c.user_id = ? AND COALESCE(c.activo, 1) = 1
            )
            WHERE saldo > 0
            ORDER BY saldo DESC
        """, (DEFAULT_USER_ID,))
        return [dict(r) for r in cursor.fetchall()]