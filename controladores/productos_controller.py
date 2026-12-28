import uuid
from database.database import get_connection

DEFAULT_USER_ID = "local-user-1"

def obtener_marcas():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, nombre FROM marcas ORDER BY id ASC")
        return [dict(row) for row in cursor.fetchall()]

def agregar_producto(nombre: str, marca_id: int, costo: float, precio_venta: float, stock: int, clave_sku: str = ""):
    producto_id = str(uuid.uuid4())
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO productos (id, user_id, marca_id, clave_sku, nombre, costo, precio_venta, stock)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (producto_id, DEFAULT_USER_ID, marca_id, clave_sku.strip(), nombre.strip(), costo, precio_venta, stock))
        conn.commit()
    return producto_id

def obtener_productos(busqueda: str = "", marca_id: int = None):
    with get_connection() as conn:
        cursor = conn.cursor()
        query = """
            SELECT p.*, m.nombre AS marca_nombre
            FROM productos p
            LEFT JOIN marcas m ON p.marca_id = m.id
            WHERE p.activo = 1 AND p.user_id = ?
        """
        params = [DEFAULT_USER_ID]

        if marca_id:
            query += " AND p.marca_id = ?"
            params.append(marca_id)

        if busqueda:
            query += " AND (LOWER(p.nombre) LIKE ? OR LOWER(p.clave_sku) LIKE ? OR LOWER(m.nombre) LIKE ?)"
            like = f"%{busqueda.lower()}%"
            params.extend([like, like, like])

        query += " ORDER BY COALESCE(m.nombre, 'ZZZ') ASC, LOWER(p.nombre) ASC"
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]

def ajustar_stock(producto_id: str, delta: int):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE productos
            SET stock = MAX(0, stock + ?)
            WHERE id = ? AND user_id = ?
        """, (delta, producto_id, DEFAULT_USER_ID))
        conn.commit()
        
def agregar_marca(nombre: str):
    nombre_limpio = nombre.strip()
    if not nombre_limpio:
        return None
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO marcas (nombre) VALUES (?)",
            (nombre_limpio,),
        )
        conn.commit()
        cursor.execute("SELECT id, nombre FROM marcas WHERE LOWER(nombre) = LOWER(?)", (nombre_limpio,))
        row = cursor.fetchone()
        return dict(row) if row else None
    
def actualizar_producto(producto_id: str, nombre: str, marca_id: int, costo: float, precio_venta: float, stock: int, clave_sku: str = ""):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE productos
            SET nombre = ?, marca_id = ?, costo = ?, precio_venta = ?, stock = ?, clave_sku = ?
            WHERE id = ? AND user_id = ?
        """, (nombre.strip(), marca_id, costo, precio_venta, max(0, stock), clave_sku.strip(), producto_id, DEFAULT_USER_ID))
        conn.commit()

def eliminar_producto(producto_id: str):
    # Borrado lógico: conserva el historial de ventas pasadas
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE productos
            SET activo = 0
            WHERE id = ? AND user_id = ?
        """, (producto_id, DEFAULT_USER_ID))
        conn.commit()

def renombrar_marca(marca_id: int, nuevo_nombre: str):
    nombre_limpio = nuevo_nombre.strip()
    if not nombre_limpio:
        return
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE marcas SET nombre = ? WHERE id = ?", (nombre_limpio, marca_id))
        conn.commit()

def eliminar_marca(marca_id: int):
    with get_connection() as conn:
        cursor = conn.cursor()
        # Si hay productos usando esta marca, se quedan sin marca (NULL) en vez de tronar
        cursor.execute("UPDATE productos SET marca_id = NULL WHERE marca_id = ?", (marca_id,))
        cursor.execute("DELETE FROM marcas WHERE id = ?", (marca_id,))
        conn.commit()