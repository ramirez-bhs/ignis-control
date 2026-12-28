import os
import shutil
import sqlite3
import uuid
from pathlib import Path

# En Android/móvil usa el almacenamiento persistente de la app;
# en PC (pruebas locales) se guarda junto a este archivo.
_data_dir = os.getenv("FLET_APP_STORAGE_DATA")
DB_PATH = (Path(_data_dir) / "ignis_control.db") if _data_dir else (Path(__file__).resolve().parent / "ignis_control.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Permite acceder a columnas por nombre
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. Usuarias
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                telefono TEXT,
                lider_id TEXT NULL,
                creado_en TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Marcas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS marcas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE
            )
        """)

        # 3. Productos / Mi Stock
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS productos (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                marca_id INTEGER,
                clave_sku TEXT,
                nombre TEXT NOT NULL,
                costo REAL NOT NULL,
                precio_venta REAL NOT NULL,
                stock INTEGER DEFAULT 0,
                foto_path TEXT,
                activo INTEGER DEFAULT 1,
                FOREIGN KEY (marca_id) REFERENCES marcas(id)
            )
        """)

        # 4. Clientas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clientas (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                nombre TEXT NOT NULL,
                apellidos TEXT DEFAULT '',
                apodo TEXT DEFAULT '',
                telefono TEXT,
                direccion TEXT DEFAULT '',
                dia_pago TEXT DEFAULT '',
                notas TEXT
            )
        """)

        # Migración automática si la tabla ya existía sin las nuevas columnas
        cursor.execute("PRAGMA table_info(clientas)")
        columnas_existentes = [row[1] for row in cursor.fetchall()]
        for col in ["apellidos", "apodo", "direccion", "dia_pago"]:
            if col not in columnas_existentes:
                cursor.execute(f"ALTER TABLE clientas ADD COLUMN {col} TEXT DEFAULT ''")

        # Dentro de init_db(), después de la migración de clientas
        cursor.execute("PRAGMA table_info(clientas)")
        columnas_clientas = [row[1] for row in cursor.fetchall()]
        if "activo" not in columnas_clientas:
            cursor.execute("ALTER TABLE clientas ADD COLUMN activo INTEGER DEFAULT 1")

        # 5. Ventas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ventas (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                clienta_id TEXT,
                total_venta REAL NOT NULL,
                total_costo REAL NOT NULL,
                estado TEXT NOT NULL,
                fecha TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (clienta_id) REFERENCES clientas(id)
            )
        """)
        # Migración automática si la tabla ventas ya existía sin la columna 'notas'
        cursor.execute("PRAGMA table_info(ventas)")
        columnas_ventas = [row[1] for row in cursor.fetchall()]
        if "notas" not in columnas_ventas:
            cursor.execute("ALTER TABLE ventas ADD COLUMN notas TEXT DEFAULT ''")

        # 6. Detalle de Venta
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS venta_detalle (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id TEXT NOT NULL,
                producto_id TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                precio_unitario REAL NOT NULL,
                costo_unitario REAL NOT NULL,
                FOREIGN KEY (venta_id) REFERENCES ventas(id),
                FOREIGN KEY (producto_id) REFERENCES productos(id)
            )
        """)

        # 7. Abonos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS abonos (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                venta_id TEXT NOT NULL,
                clienta_id TEXT NOT NULL,
                monto REAL NOT NULL,
                fecha TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (venta_id) REFERENCES ventas(id),
                FOREIGN KEY (clienta_id) REFERENCES clientas(id)
            )
        """)

        # Precargar marcas principales SOLO si la tabla está vacía (primera vez)
        cursor.execute("SELECT COUNT(*) FROM marcas")
        if cursor.fetchone()[0] == 0:
            marcas_base = ["Jafra", "Avon", "Betterware", "Tupperware", "Stanhome", "Otra"]
            for marca in marcas_base:
                cursor.execute("INSERT OR IGNORE INTO marcas (nombre) VALUES (?)", (marca,))

        # 8. Configuración / Plantillas de WhatsApp
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            )
        """)

        # Crear usuaria local por defecto si no existe
        cursor.execute("SELECT id FROM usuarios LIMIT 1")
        if cursor.fetchone() is None:
            cursor.execute(
                "INSERT INTO usuarios (id, nombre) VALUES (?, ?)",
                ("local-user-1", "Mi Negocio")
            )

        # Plantillas por defecto si no existen
        plantillas_default = {
            "wa_cobro": "Hola {nombre}, te comparto el resumen de tu saldo pendiente de ${saldo} de tus productos. ¡Muchas gracias!",
            "wa_saludo": "¡Hola {nombre}! Te saludo para compartirte novedades y catálogos de la temporada."
        }
        for clave, valor in plantillas_default.items():
            cursor.execute("INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?)", (clave, valor))

        conn.commit()


def exportar_bd(destino: str) -> tuple[bool, str]:
    """Copia ignis_control.db a la ruta elegida por la usuaria."""
    try:
        if not DB_PATH.exists():
            return False, "No se encontró la base de datos."
        with sqlite3.connect(DB_PATH) as conn:
            conn.commit()
        shutil.copy2(DB_PATH, destino)
        return True, "Respaldo exportado correctamente."
    except Exception as ex:
        return False, f"Error al exportar: {ex}"


def importar_bd(origen: str) -> tuple[bool, str]:
    """Valida y reemplaza ignis_control.db con el respaldo seleccionado."""
    try:
        origen_path = Path(origen)
        if not origen_path.exists():
            return False, "El archivo seleccionado no existe."
        with sqlite3.connect(origen_path) as test_conn:
            test_conn.execute("SELECT name FROM sqlite_master LIMIT 1;")
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen_path, DB_PATH)
        return True, "Respaldo restaurado correctamente."
    except Exception as ex:
        return False, f"El archivo no es una BD válida: {ex}"