import uuid
from database.database import get_connection

DEFAULT_USER_ID = "local-user-1"

def agregar_clienta(
    nombre: str,
    apellidos: str = "",
    apodo: str = "",
    telefono: str = "",
    direccion: str = "",
    dia_pago: str = "",
    notas: str = "",
):
    clienta_id = str(uuid.uuid4())
    tel_limpio = "".join(ch for ch in (telefono or "") if ch.isdigit())
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO clientas (id, user_id, nombre, apellidos, apodo, telefono, direccion, dia_pago, notas)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            clienta_id,
            DEFAULT_USER_ID,
            nombre.strip(),
            (apellidos or "").strip(),
            (apodo or "").strip(),
            tel_limpio,
            (direccion or "").strip(),
            (dia_pago or "").strip(),
            (notas or "").strip(),
        ))
        conn.commit()
    return clienta_id

def actualizar_clienta(
    clienta_id: str,
    nombre: str,
    apellidos: str = "",
    apodo: str = "",
    telefono: str = "",
    direccion: str = "",
    dia_pago: str = "",
    notas: str = "",
):
    tel_limpio = "".join(ch for ch in (telefono or "") if ch.isdigit())
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE clientas
            SET nombre = ?, apellidos = ?, apodo = ?, telefono = ?, direccion = ?, dia_pago = ?, notas = ?
            WHERE id = ? AND user_id = ?
        """, (
            nombre.strip(),
            (apellidos or "").strip(),
            (apodo or "").strip(),
            tel_limpio,
            (direccion or "").strip(),
            (dia_pago or "").strip(),
            (notas or "").strip(),
            clienta_id,
            DEFAULT_USER_ID,
        ))
        conn.commit()

def eliminar_clienta(clienta_id: str, marcar_incobrable: bool = True):
    with get_connection() as conn:
        cursor = conn.cursor()
        # 1. Desactivar clienta (no se borra físicamente para no romper el historial)
        cursor.execute(
            "UPDATE clientas SET activo = 0 WHERE id = ? AND user_id = ?",
            (clienta_id, DEFAULT_USER_ID),
        )
        # 2. Si aún debía algo, sus ventas pendientes pasan a 'incobrable'
        #    Sus ABONOS NO SE BORRAN porque ese dinero ya entró a tu bolsa.
        if marcar_incobrable:
            cursor.execute(
                "UPDATE ventas SET estado = 'incobrable' WHERE clienta_id = ? AND estado = 'pendiente'",
                (clienta_id,),
            )
        conn.commit()

def obtener_clientas(busqueda: str = ""):
    with get_connection() as conn:
        cursor = conn.cursor()
        query = """
            SELECT
                c.*,
                COALESCE((
                    SELECT SUM(v.total_venta)
                    FROM ventas v
                    WHERE v.clienta_id = c.id AND v.estado = 'pendiente'
                ), 0) AS total_pendiente,
                COALESCE((
                    SELECT SUM(a.monto)
                    FROM abonos a
                    JOIN ventas v ON a.venta_id = v.id
                    WHERE v.clienta_id = c.id AND v.estado = 'pendiente'
                ), 0) AS total_abonado
            FROM clientas c
            WHERE c.user_id = ? AND COALESCE(c.activo, 1) = 1
        """
        params = [DEFAULT_USER_ID]

        if busqueda:
            query += """ AND (
                LOWER(c.nombre) LIKE ?
                OR LOWER(COALESCE(c.apellidos, '')) LIKE ?
                OR LOWER(COALESCE(c.apodo, '')) LIKE ?
                OR c.telefono LIKE ?
            )"""
            like = f"%{busqueda.lower()}%"
            params.extend([like, like, like, like])

        query += " ORDER BY LOWER(c.nombre) ASC, LOWER(COALESCE(c.apellidos, '')) ASC"
        cursor.execute(query, params)

        resultados = []
        for row in cursor.fetchall():
            item = dict(row)
            item["saldo_pendiente"] = max(0.0, item["total_pendiente"] - item["total_abonado"])
            item["nombre_completo"] = f"{item['nombre']} {item.get('apellidos') or ''}".strip()
            item["saludo_nombre"] = (item.get("apodo") or "").strip() or item["nombre"].strip().split(" ")[0]
            resultados.append(item)
        return resultados

def obtener_plantillas_wa():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT clave, valor FROM configuracion WHERE clave IN ('wa_cobro', 'wa_saludo')")
        rows = {row["clave"]: row["valor"] for row in cursor.fetchall()}
        return {
            "wa_cobro": rows.get("wa_cobro", "Hola {nombre}, te comparto el resumen de tu saldo pendiente de ${saldo} de tus productos. ¡Muchas gracias!"),
            "wa_saludo": rows.get("wa_saludo", "¡Hola {nombre}! Te saludo para compartirte novedades y catálogos de la temporada."),
        }

def guardar_plantillas_wa(wa_cobro: str, wa_saludo: str):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO configuracion (clave, valor) VALUES ('wa_cobro', ?)", (wa_cobro.strip(),))
        cursor.execute("INSERT OR REPLACE INTO configuracion (clave, valor) VALUES ('wa_saludo', ?)", (wa_saludo.strip(),))
        conn.commit()