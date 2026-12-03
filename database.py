"""
database.py - Módulo de Gestión de Base de Datos SQLite para StockMaster

Concentra la conexión a SQLite3, la creación de tablas relacionales,
las reglas de integridad (no stock negativo, SKU único, bloqueo de borrado
con historial) y las operaciones CRUD/Kardex/Ventas.
"""

import sqlite3
import os
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

import config

DB_PATH = config.DB_PATH


def get_connection() -> sqlite3.Connection:
    """Retorna una conexión SQLite con llaves foráneas activas y filas tipo diccionario."""
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Inicializa las tablas relacionales, configuración y datos semilla si la BD está vacía."""
    conn = get_connection()
    cursor = conn.cursor()

    # Tabla de Configuración de la Tienda
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS configuracion (
            clave TEXT PRIMARY KEY,
            valor TEXT NOT NULL
        );
    """)

    # Tabla de Categorías
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT UNIQUE NOT NULL,
            descripcion TEXT
        );
    """)

    # Tabla de Proveedores
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            contacto TEXT,
            telefono TEXT,
            email TEXT,
            direccion TEXT
        );
    """)

    # Tabla de Productos
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            id_categoria INTEGER,
            id_proveedor INTEGER,
            precio_compra REAL NOT NULL CHECK(precio_compra >= 0),
            precio_venta REAL NOT NULL CHECK(precio_venta >= 0),
            stock_actual INTEGER NOT NULL DEFAULT 0 CHECK(stock_actual >= 0),
            stock_minimo INTEGER NOT NULL DEFAULT 5 CHECK(stock_minimo >= 0),
            ubicacion TEXT DEFAULT 'Mostrador / Estante 1',
            fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (id_categoria) REFERENCES categorias(id) ON DELETE SET NULL,
            FOREIGN KEY (id_proveedor) REFERENCES proveedores(id) ON DELETE SET NULL
        );
    """)

    # Tabla de Movimientos de Almacén (Kardex)
    # Permite cantidad >= 0 para soportar ajustes de conteo físico en 0 y
    # usa ON DELETE RESTRICT para proteger el historial del inventario.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS movimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_producto INTEGER NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SALIDA', 'AJUSTE')),
            cantidad INTEGER NOT NULL CHECK(cantidad >= 0),
            costo_unitario REAL CHECK(costo_unitario IS NULL OR costo_unitario >= 0),
            motivo TEXT,
            fecha_movimiento TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            usuario TEXT DEFAULT 'Encargado de Tienda',
            FOREIGN KEY (id_producto) REFERENCES productos(id) ON DELETE RESTRICT
        );
    """)

    # Tabla de Ventas (Despacho de Tienda)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folio TEXT UNIQUE NOT NULL,
            fecha_venta TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            subtotal REAL NOT NULL CHECK(subtotal >= 0),
            iva REAL NOT NULL CHECK(iva >= 0),
            total REAL NOT NULL CHECK(total >= 0),
            metodo_pago TEXT NOT NULL DEFAULT 'Efectivo'
        );
    """)

    # Tabla de Detalle de Venta
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS detalle_ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_venta INTEGER NOT NULL,
            id_producto INTEGER NOT NULL,
            cantidad INTEGER NOT NULL CHECK(cantidad > 0),
            precio_unitario REAL NOT NULL CHECK(precio_unitario >= 0),
            subtotal REAL NOT NULL CHECK(subtotal >= 0),
            FOREIGN KEY (id_venta) REFERENCES ventas(id) ON DELETE CASCADE,
            FOREIGN KEY (id_producto) REFERENCES productos(id) ON DELETE RESTRICT
        );
    """)

    # Migrar restricción antigua de movimientos si proviene de una versión previa
    _migrate_movements_table_if_needed(conn)

    # Valores iniciales de configuración de tienda
    default_settings = [
        ("store_name", config.DEFAULT_STORE_NAME),
        ("owner_name", config.DEFAULT_OWNER_OR_USER),
        ("iva_rate", str(config.DEFAULT_IVA_RATE)),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?);",
        default_settings,
    )

    conn.commit()

    # Precargar datos de ejemplo únicamente si no existen categorías
    cursor.execute("SELECT COUNT(*) AS total FROM categorias;")
    if cursor.fetchone()["total"] == 0:
        _seed_initial_data(conn)

    conn.close()


def _migrate_movements_table_if_needed(conn: sqlite3.Connection):
    """Actualiza el esquema de movimientos si una BD existente tenía CHECK(cantidad > 0)."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'movimientos';"
    )
    row = cursor.fetchone()
    if not row or not row["sql"]:
        return

    table_sql = row["sql"]
    if "CHECK(cantidad > 0)" in table_sql or "ON DELETE CASCADE" in table_sql:
        cursor.execute("PRAGMA foreign_keys = OFF;")
        cursor.execute("""
            CREATE TABLE movimientos_nueva (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_producto INTEGER NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SALIDA', 'AJUSTE')),
                cantidad INTEGER NOT NULL CHECK(cantidad >= 0),
                costo_unitario REAL CHECK(costo_unitario IS NULL OR costo_unitario >= 0),
                motivo TEXT,
                fecha_movimiento TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                usuario TEXT DEFAULT 'Encargado de Tienda',
                FOREIGN KEY (id_producto) REFERENCES productos(id) ON DELETE RESTRICT
            );
        """)
        cursor.execute("""
            INSERT INTO movimientos_nueva (id, id_producto, tipo, cantidad, costo_unitario, motivo, fecha_movimiento, usuario)
            SELECT id, id_producto, tipo, cantidad, costo_unitario, motivo, fecha_movimiento, usuario
            FROM movimientos;
        """)
        cursor.execute("DROP TABLE movimientos;")
        cursor.execute("ALTER TABLE movimientos_nueva RENAME TO movimientos;")
        cursor.execute("PRAGMA foreign_keys = ON;")
        conn.commit()


def _seed_initial_data(conn: sqlite3.Connection):
    """Puebla la base de datos con datos iniciales de ejemplo para probar el sistema."""
    cursor = conn.cursor()

    categorias = [
        ("Abarrotes y Granos", "Productos básicos de despensa como arroz, frijol y aceite"),
        ("Bebidas y Refrescos", "Aguas embotelladas, jugos, refrescos y energizantes"),
        ("Lácteos y Derivados", "Leche, quesos, yogures y cremas refrigeradas"),
        ("Snacks y Golosinas", "Papas fritas, galletas, chocolates y botanas"),
        ("Limpieza del Hogar", "Detergentes, desinfectantes, esponjas y aromatizantes"),
        ("Higiene Personal", "Jabones corporales, pasta dental y champú"),
    ]
    cursor.executemany(
        "INSERT INTO categorias (nombre, descripcion) VALUES (?, ?);", categorias
    )

    proveedores = [
        ("Distribuidora Alimentos del Norte", "Carlos Mendoza", "555-123-4567", "ventas@ejemplo-norte.com", "Av. Industrial #104"),
        ("Comercializadora de Bebidas", "Sofía Ramírez", "555-987-6543", "pedidos@ejemplo-bebidas.com", "Bodega Central #8"),
        ("Lácteos La Campiña", "Miguel Ángel Castro", "555-456-7890", "contacto@ejemplo-lacteos.com", "Carretera Km 12"),
        ("Insumos y Limpieza Integral", "Patricia Gómez", "555-789-0123", "atencion@ejemplo-limpieza.com", "Calle Comercio #45"),
    ]
    cursor.executemany(
        """
        INSERT INTO proveedores (nombre, contacto, telefono, email, direccion)
        VALUES (?, ?, ?, ?, ?);
        """,
        proveedores,
    )

    # Catálogo inicial de ejemplo (3 productos quedan intencionalmente con stock bajo)
    productos = [
        ("AB-001", "Arroz Extra 1kg", 1, 1, 18.50, 26.00, 45, 10, "Pasillo 1 - Estante A"),
        ("AB-002", "Frijol Negro 1kg", 1, 1, 24.00, 34.50, 30, 10, "Pasillo 1 - Estante A"),
        ("AB-003", "Aceite Vegetal 900ml", 1, 1, 32.00, 44.00, 22, 8, "Pasillo 1 - Estante B"),
        ("AB-004", "Atún en Agua 140g", 1, 1, 14.00, 21.00, 4, 12, "Pasillo 1 - Estante C"),
        ("AB-005", "Azúcar Estándar 1kg", 1, 1, 22.00, 30.00, 18, 10, "Pasillo 1 - Estante B"),
        ("BE-101", "Refresco Cola 2L", 2, 2, 25.00, 36.00, 35, 10, "Refrigerador 1"),
        ("BE-102", "Agua Natural 1.5L", 2, 2, 10.00, 16.50, 50, 15, "Refrigerador 2"),
        ("BE-103", "Jugo de Naranja 1L", 2, 2, 17.00, 25.00, 3, 8, "Refrigerador 1"),
        ("LA-201", "Leche Entera 1L", 3, 3, 19.00, 27.50, 28, 12, "Nevera 1"),
        ("LA-202", "Queso Panela 400g", 3, 3, 42.00, 60.00, 14, 5, "Nevera 1"),
        ("LA-203", "Yogurt Bebible 1kg", 3, 3, 28.00, 39.00, 11, 6, "Nevera 2"),
        ("SN-301", "Papas Fritas Sal 160g", 4, 1, 15.00, 24.00, 40, 10, "Góndola 1"),
        ("SN-302", "Galletas con Chispas 250g", 4, 1, 16.50, 25.00, 25, 8, "Góndola 2"),
        ("LI-401", "Detergente en Polvo 1kg", 5, 4, 26.00, 38.00, 20, 8, "Estante Limpieza A"),
        ("LI-402", "Cloro Líquido 1L", 5, 4, 11.50, 18.00, 32, 10, "Estante Limpieza B"),
        ("HI-501", "Jabón de Tocador 135g", 6, 4, 9.50, 15.00, 2, 10, "Estante Higiene A"),
    ]

    cursor.executemany(
        """
        INSERT INTO productos (sku, nombre, id_categoria, id_proveedor, precio_compra, precio_venta, stock_actual, stock_minimo, ubicacion)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        productos,
    )

    for prod in productos:
        cursor.execute("SELECT id FROM productos WHERE sku = ?;", (prod[0],))
        row = cursor.fetchone()
        if row:
            cursor.execute(
                """
                INSERT INTO movimientos (id_producto, tipo, cantidad, costo_unitario, motivo, usuario)
                VALUES (?, 'ENTRADA', ?, ?, 'Carga inicial de ejemplo', 'Sistema');
                """,
                (row["id"], prod[6], prod[4]),
            )

    conn.commit()


# ==========================================
# CONFIGURACIÓN DE LA TIENDA
# ==========================================

def get_store_settings() -> Dict[str, Any]:
    """Devuelve el nombre de la tienda, responsable e IVA configurado."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT clave, valor FROM configuracion;")
    raw = {row["clave"]: row["valor"] for row in cursor.fetchall()}
    conn.close()

    try:
        iva_rate = float(raw.get("iva_rate", config.DEFAULT_IVA_RATE))
    except (TypeError, ValueError):
        iva_rate = config.DEFAULT_IVA_RATE

    return {
        "store_name": raw.get("store_name") or config.DEFAULT_STORE_NAME,
        "owner_name": raw.get("owner_name") or config.DEFAULT_OWNER_OR_USER,
        "iva_rate": iva_rate,
    }


def update_store_settings(store_name: str, owner_name: str, iva_rate: float) -> Tuple[bool, str]:
    """Actualiza y guarda los parámetros básicos de la tienda en SQLite."""
    clean_store = (store_name or "").strip()
    clean_owner = (owner_name or "").strip()

    if not clean_store:
        return False, "El nombre de la tienda no puede estar vacío."
    if not clean_owner:
        clean_owner = config.DEFAULT_OWNER_OR_USER
    if iva_rate < 0 or iva_rate > 1:
        return False, "La tasa de IVA debe estar entre 0.0 y 1.0 (ejemplo: 0.16 para 16%)."

    conn = get_connection()
    cursor = conn.cursor()
    try:
        pairs = [
            ("store_name", clean_store),
            ("owner_name", clean_owner),
            ("iva_rate", f"{iva_rate:.4f}".rstrip("0").rstrip(".") or "0"),
        ]
        cursor.executemany(
            """
            INSERT INTO configuracion (clave, valor) VALUES (?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor;
            """,
            pairs,
        )
        conn.commit()
        return True, "Configuración de la tienda actualizada."
    except Exception as e:
        conn.rollback()
        return False, f"Error al guardar configuración: {e}"
    finally:
        conn.close()


# ==========================================
# MÓDULO DE PRODUCTOS (CRUD)
# ==========================================

def _validate_product_fields(
    sku: str,
    nombre: str,
    precio_compra: float,
    precio_venta: float,
    stock_minimo: int,
    stock_inicial: Optional[int] = None,
) -> Optional[str]:
    """Valida reglas de negocio comunes antes de insertar o actualizar un producto."""
    if not (sku or "").strip():
        return "El código SKU es obligatorio."
    if not (nombre or "").strip():
        return "El nombre del producto es obligatorio."
    if precio_compra < 0 or precio_venta < 0:
        return "Los precios de compra y venta no pueden ser negativos."
    if stock_minimo < 0:
        return "El stock mínimo no puede ser negativo."
    if stock_inicial is not None and stock_inicial < 0:
        return "El stock inicial no puede ser negativo."
    return None


def get_products(
    search_text: str = "",
    category_id: Optional[int] = None,
    only_low_stock: bool = False,
) -> List[Dict[str, Any]]:
    """Obtiene el listado de productos con filtros opcionales de búsqueda, categoría y stock bajo."""
    conn = get_connection()
    cursor = conn.cursor()

    query = """
        SELECT
            p.id, p.sku, p.nombre, p.precio_compra, p.precio_venta,
            p.stock_actual, p.stock_minimo, p.ubicacion, p.fecha_registro,
            c.id AS categoria_id, c.nombre AS categoria_nombre,
            pr.id AS proveedor_id, pr.nombre AS proveedor_nombre
        FROM productos p
        LEFT JOIN categorias c ON p.id_categoria = c.id
        LEFT JOIN proveedores pr ON p.id_proveedor = pr.id
        WHERE 1=1
    """
    params: List[Any] = []

    if search_text:
        term = f"%{search_text.strip()}%"
        query += " AND (p.nombre LIKE ? OR p.sku LIKE ? OR p.ubicacion LIKE ?)"
        params.extend([term, term, term])

    if category_id:
        query += " AND p.id_categoria = ?"
        params.append(category_id)

    if only_low_stock:
        query += " AND p.stock_actual <= p.stock_minimo"

    query += " ORDER BY p.id DESC;"

    cursor.execute(query, params)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def get_product_by_id(product_id: int) -> Optional[Dict[str, Any]]:
    """Busca un producto por su clave primaria."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            p.*,
            c.nombre AS categoria_nombre,
            pr.nombre AS proveedor_nombre
        FROM productos p
        LEFT JOIN categorias c ON p.id_categoria = c.id
        LEFT JOIN proveedores pr ON p.id_proveedor = pr.id
        WHERE p.id = ?;
        """,
        (product_id,),
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_product_by_sku(sku: str) -> Optional[Dict[str, Any]]:
    """Busca un producto por su código SKU (sin distinguir mayúsculas/minúsculas)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM productos WHERE UPPER(sku) = UPPER(?);", (sku.strip(),)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def create_product(
    sku: str,
    nombre: str,
    id_categoria: Optional[int],
    id_proveedor: Optional[int],
    precio_compra: float,
    precio_venta: float,
    stock_inicial: int,
    stock_minimo: int,
    ubicacion: str,
    usuario: Optional[str] = None,
) -> Tuple[bool, str]:
    """Crea un producto validando SKU único, valores no negativos y registrando stock inicial."""
    validation_error = _validate_product_fields(
        sku, nombre, precio_compra, precio_venta, stock_minimo, stock_inicial
    )
    if validation_error:
        return False, validation_error

    clean_sku = sku.strip().upper()
    clean_name = nombre.strip()
    clean_loc = (ubicacion or "").strip() or config.DEFAULT_LOCATION
    actor = (usuario or "").strip() or get_store_settings()["owner_name"]

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO productos (sku, nombre, id_categoria, id_proveedor, precio_compra, precio_venta, stock_actual, stock_minimo, ubicacion)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                clean_sku,
                clean_name,
                id_categoria,
                id_proveedor,
                precio_compra,
                precio_venta,
                stock_inicial,
                stock_minimo,
                clean_loc,
            ),
        )

        prod_id = cursor.lastrowid
        if stock_inicial > 0:
            cursor.execute(
                """
                INSERT INTO movimientos (id_producto, tipo, cantidad, costo_unitario, motivo, usuario)
                VALUES (?, 'ENTRADA', ?, ?, 'Stock inicial de registro', ?);
                """,
                (prod_id, stock_inicial, precio_compra, actor),
            )

        conn.commit()
        return True, "Producto registrado exitosamente."
    except sqlite3.IntegrityError as e:
        conn.rollback()
        if "UNIQUE constraint failed: productos.sku" in str(e):
            return False, f"El código SKU '{clean_sku}' ya está registrado con otro producto."
        return False, f"Error de integridad en los datos: {e}"
    except Exception as e:
        conn.rollback()
        return False, f"Error al guardar producto: {e}"
    finally:
        conn.close()


def update_product(
    product_id: int,
    sku: str,
    nombre: str,
    id_categoria: Optional[int],
    id_proveedor: Optional[int],
    precio_compra: float,
    precio_venta: float,
    stock_minimo: int,
    ubicacion: str,
) -> Tuple[bool, str]:
    """Actualiza los datos informativos y precios de un producto existente."""
    validation_error = _validate_product_fields(
        sku, nombre, precio_compra, precio_venta, stock_minimo
    )
    if validation_error:
        return False, validation_error

    clean_sku = sku.strip().upper()
    clean_name = nombre.strip()
    clean_loc = (ubicacion or "").strip()

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            UPDATE productos
            SET sku = ?, nombre = ?, id_categoria = ?, id_proveedor = ?,
                precio_compra = ?, precio_venta = ?, stock_minimo = ?, ubicacion = ?
            WHERE id = ?;
            """,
            (
                clean_sku,
                clean_name,
                id_categoria,
                id_proveedor,
                precio_compra,
                precio_venta,
                stock_minimo,
                clean_loc,
                product_id,
            ),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return False, "El producto seleccionado no existe."
        conn.commit()
        return True, "Producto actualizado correctamente."
    except sqlite3.IntegrityError:
        conn.rollback()
        return False, f"El código SKU '{clean_sku}' ya pertenece a otro producto."
    except Exception as e:
        conn.rollback()
        return False, f"Error al actualizar producto: {e}"
    finally:
        conn.close()


def delete_product(product_id: int) -> Tuple[bool, str]:
    """Elimina un producto únicamente si no tiene ventas ni movimientos en Kardex."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT COUNT(*) AS total FROM detalle_ventas WHERE id_producto = ?;",
            (product_id,),
        )
        if cursor.fetchone()["total"] > 0:
            return (
                False,
                "No se puede eliminar el producto porque tiene ventas históricas asociadas (integridad contable).",
            )

        cursor.execute(
            "SELECT COUNT(*) AS total FROM movimientos WHERE id_producto = ?;",
            (product_id,),
        )
        if cursor.fetchone()["total"] > 0:
            return (
                False,
                "No se puede eliminar el producto porque tiene movimientos registrados en el Kardex.",
            )

        cursor.execute("DELETE FROM productos WHERE id = ?;", (product_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            return False, "El producto no existe."

        conn.commit()
        return True, "Producto eliminado correctamente."
    except Exception as e:
        conn.rollback()
        return False, f"Error al eliminar producto: {e}"
    finally:
        conn.close()


# ==========================================
# MÓDULO DE MOVIMIENTOS Y KARDEX (ALMACÉN)
# ==========================================

def register_movement(
    product_id: int,
    tipo: str,
    cantidad: int,
    costo_unitario: float,
    motivo: str,
    usuario: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Registra una entrada, salida o ajuste físico de inventario de forma transaccional.
    - ENTRADA: suma cantidad (> 0) al stock actual.
    - SALIDA: resta cantidad (> 0) validando que no quede stock negativo.
    - AJUSTE: fija el stock actual al conteo físico indicado (>= 0).
    """
    if tipo in ("ENTRADA", "SALIDA") and cantidad <= 0:
        return False, "La cantidad del movimiento debe ser mayor a cero."
    if tipo == "AJUSTE" and cantidad < 0:
        return False, "El conteo físico no puede ser negativo."
    if costo_unitario is not None and costo_unitario < 0:
        return False, "El costo unitario no puede ser negativo."

    actor = (usuario or "").strip() or get_store_settings()["owner_name"]

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT stock_actual, nombre FROM productos WHERE id = ?;", (product_id,)
        )
        prod = cursor.fetchone()
        if not prod:
            return False, "El producto especificado no existe."

        stock_actual = prod["stock_actual"]
        nombre = prod["nombre"]

        if tipo == "ENTRADA":
            nuevo_stock = stock_actual + cantidad
        elif tipo == "SALIDA":
            if cantidad > stock_actual:
                return (
                    False,
                    f"Stock insuficiente para '{nombre}'. Disponible: {stock_actual}, solicitado: {cantidad}.",
                )
            nuevo_stock = stock_actual - cantidad
        elif tipo == "AJUSTE":
            nuevo_stock = cantidad
        else:
            return False, f"Tipo de movimiento '{tipo}' no reconocido."

        cursor.execute(
            """
            INSERT INTO movimientos (id_producto, tipo, cantidad, costo_unitario, motivo, usuario)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (product_id, tipo, cantidad, costo_unitario, (motivo or "").strip(), actor),
        )

        cursor.execute(
            "UPDATE productos SET stock_actual = ? WHERE id = ?;",
            (nuevo_stock, product_id),
        )

        conn.commit()
        return (
            True,
            f"Movimiento registrado. Nuevo stock de '{nombre}': {nuevo_stock} unidades.",
        )
    except Exception as e:
        conn.rollback()
        return False, f"Error al procesar movimiento de almacén: {e}"
    finally:
        conn.close()


def get_movements(
    limit: int = 200,
    product_id: Optional[int] = None,
    tipo: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Obtiene el historial de movimientos de almacén con información del producto."""
    conn = get_connection()
    cursor = conn.cursor()
    query = """
        SELECT
            m.id, m.tipo, m.cantidad, m.costo_unitario, m.motivo,
            m.fecha_movimiento, m.usuario,
            p.sku, p.nombre AS producto_nombre, p.stock_actual
        FROM movimientos m
        JOIN productos p ON m.id_producto = p.id
        WHERE 1=1
    """
    params: List[Any] = []
    if product_id:
        query += " AND m.id_producto = ?"
        params.append(product_id)
    if tipo and tipo != "TODOS":
        query += " AND m.tipo = ?"
        params.append(tipo)

    query += " ORDER BY m.id DESC LIMIT ?;"
    params.append(limit)

    cursor.execute(query, params)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


# ==========================================
# MÓDULO DE VENTAS / DESPACHO RÁPIDO
# ==========================================

def process_sale(
    cart_items: List[Dict[str, Any]],
    metodo_pago: str = "Efectivo",
    iva_tasa: Optional[float] = None,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Procesa una venta completa en una transacción atómica (todo o nada):
    1. Verifica que cada artículo tenga cantidad > 0 y stock suficiente en BD.
    2. Calcula subtotal, IVA y total usando los precios registrados en BD.
    3. Inserta la venta, sus líneas, descuenta existencias y registra salidas en Kardex.
    """
    if not cart_items:
        return False, "El carrito de despacho está vacío.", None

    settings = get_store_settings()
    rate = settings["iva_rate"] if iva_tasa is None else float(iva_tasa)
    if rate < 0 or rate > 1:
        return False, "La tasa de IVA debe estar entre 0.0 y 1.0.", None

    conn = get_connection()
    cursor = conn.cursor()
    try:
        validated_items: List[Dict[str, Any]] = []
        requested_by_product: Dict[int, int] = {}

        # Agrupar cantidades por producto por si el carrito repite líneas
        for item in cart_items:
            qty = int(item.get("cantidad", 0))
            if qty <= 0:
                raise ValueError("La cantidad de cada artículo en la venta debe ser mayor a cero.")
            pid = item["id"]
            requested_by_product[pid] = requested_by_product.get(pid, 0) + qty

        # Validar existencias totales contra la base de datos
        product_cache: Dict[int, sqlite3.Row] = {}
        for pid, total_qty in requested_by_product.items():
            cursor.execute(
                "SELECT id, sku, nombre, precio_compra, precio_venta, stock_actual FROM productos WHERE id = ?;",
                (pid,),
            )
            prod = cursor.fetchone()
            if not prod:
                raise ValueError(f"Producto con ID {pid} no encontrado.")
            if prod["stock_actual"] < total_qty:
                raise ValueError(
                    f"Stock insuficiente para '{prod['nombre']}'. Disponible: {prod['stock_actual']}, Requerido: {total_qty}."
                )
            product_cache[pid] = prod

        for item in cart_items:
            prod = product_cache[item["id"]]
            qty = int(item["cantidad"])
            validated_items.append(
                {
                    "id": prod["id"],
                    "sku": prod["sku"],
                    "nombre": prod["nombre"],
                    "precio_compra": prod["precio_compra"],
                    "precio_venta": prod["precio_venta"],
                    "cantidad": qty,
                }
            )

        subtotal = sum(it["precio_venta"] * it["cantidad"] for it in validated_items)
        iva = subtotal * rate
        total = subtotal + iva
        folio = f"VTA-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"

        cursor.execute(
            """
            INSERT INTO ventas (folio, subtotal, iva, total, metodo_pago)
            VALUES (?, ?, ?, ?, ?);
            """,
            (folio, subtotal, iva, total, metodo_pago),
        )
        venta_id = cursor.lastrowid

        for it in validated_items:
            item_subtotal = it["precio_venta"] * it["cantidad"]
            cursor.execute(
                """
                INSERT INTO detalle_ventas (id_venta, id_producto, cantidad, precio_unitario, subtotal)
                VALUES (?, ?, ?, ?, ?);
                """,
                (venta_id, it["id"], it["cantidad"], it["precio_venta"], item_subtotal),
            )

            cursor.execute(
                """
                UPDATE productos
                SET stock_actual = stock_actual - ?
                WHERE id = ?;
                """,
                (it["cantidad"], it["id"]),
            )

            cursor.execute(
                """
                INSERT INTO movimientos (id_producto, tipo, cantidad, costo_unitario, motivo, usuario)
                VALUES (?, 'SALIDA', ?, ?, ?, ?);
                """,
                (
                    it["id"],
                    it["cantidad"],
                    it["precio_compra"],
                    f"Venta de mostrador Folio: {folio}",
                    settings["owner_name"],
                ),
            )

        conn.commit()

        receipt_data = {
            "folio": folio,
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "subtotal": subtotal,
            "iva": iva,
            "iva_rate": rate,
            "total": total,
            "metodo_pago": metodo_pago,
            "store_name": settings["store_name"],
            "items": validated_items,
        }
        return True, f"Venta {folio} registrada exitosamente.", receipt_data

    except ValueError as ve:
        conn.rollback()
        return False, str(ve), None
    except Exception as e:
        conn.rollback()
        return False, f"Error al procesar la venta: {e}", None
    finally:
        conn.close()


def get_recent_sales(limit: int = 50) -> List[Dict[str, Any]]:
    """Devuelve las últimas ventas registradas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT v.*, COUNT(dv.id) AS total_articulos
        FROM ventas v
        LEFT JOIN detalle_ventas dv ON v.id = dv.id_venta
        GROUP BY v.id
        ORDER BY v.id DESC
        LIMIT ?;
        """,
        (limit,),
    )
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


# ==========================================
# MÓDULO DE CATEGORÍAS Y PROVEEDORES
# ==========================================

def get_categories() -> List[Dict[str, Any]]:
    """Obtiene todas las categorías registradas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM categorias ORDER BY nombre ASC;")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def add_category(nombre: str, descripcion: str = "") -> Tuple[bool, str]:
    """Agrega una nueva categoría al sistema."""
    clean_name = (nombre or "").strip()
    if not clean_name:
        return False, "El nombre de la categoría es obligatorio."

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO categorias (nombre, descripcion) VALUES (?, ?);",
            (clean_name, (descripcion or "").strip()),
        )
        conn.commit()
        return True, "Categoría agregada exitosamente."
    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "Ya existe una categoría con ese nombre."
    except Exception as e:
        conn.rollback()
        return False, f"Error al agregar categoría: {e}"
    finally:
        conn.close()


def get_suppliers() -> List[Dict[str, Any]]:
    """Obtiene todos los proveedores registrados."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM proveedores ORDER BY nombre ASC;")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def add_supplier(
    nombre: str,
    contacto: str = "",
    telefono: str = "",
    email: str = "",
    direccion: str = "",
) -> Tuple[bool, str]:
    """Registra un nuevo proveedor."""
    clean_name = (nombre or "").strip()
    if not clean_name:
        return False, "El nombre del proveedor es obligatorio."

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO proveedores (nombre, contacto, telefono, email, direccion)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                clean_name,
                (contacto or "").strip(),
                (telefono or "").strip(),
                (email or "").strip(),
                (direccion or "").strip(),
            ),
        )
        conn.commit()
        return True, "Proveedor registrado exitosamente."
    except Exception as e:
        conn.rollback()
        return False, f"Error al registrar proveedor: {e}"
    finally:
        conn.close()


# ==========================================
# MÉTRICAS Y DASHBOARD
# ==========================================

def get_dashboard_metrics() -> Dict[str, Any]:
    """Calcula indicadores clave (KPIs) de inventario y ventas del día."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT
            COUNT(*) AS total_productos,
            COALESCE(SUM(stock_actual), 0) AS total_unidades,
            COALESCE(SUM(stock_actual * precio_compra), 0.0) AS valor_almacen_costo,
            COALESCE(SUM(stock_actual * precio_venta), 0.0) AS valor_almacen_venta,
            COUNT(CASE WHEN stock_actual <= stock_minimo THEN 1 END) AS alertas_stock_bajo
        FROM productos;
        """
    )
    prod_metrics = dict(cursor.fetchone())

    cursor.execute("SELECT COUNT(*) AS total_proveedores FROM proveedores;")
    prod_metrics["total_proveedores"] = cursor.fetchone()["total_proveedores"]

    cursor.execute("SELECT COUNT(*) AS total_categorias FROM categorias;")
    prod_metrics["total_categorias"] = cursor.fetchone()["total_categorias"]

    cursor.execute(
        """
        SELECT
            COUNT(*) AS total_ventas_hoy,
            COALESCE(SUM(total), 0.0) AS ingresos_hoy
        FROM ventas
        WHERE DATE(fecha_venta) = DATE('now', 'localtime');
        """
    )
    ventas_hoy = dict(cursor.fetchone())
    prod_metrics.update(ventas_hoy)

    conn.close()
    return prod_metrics


def get_low_stock_alerts() -> List[Dict[str, Any]]:
    """Obtiene los productos cuyo stock actual es menor o igual al stock mínimo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            p.sku, p.nombre, p.stock_actual, p.stock_minimo, p.ubicacion,
            c.nombre AS categoria, pr.nombre AS proveedor
        FROM productos p
        LEFT JOIN categorias c ON p.id_categoria = c.id
        LEFT JOIN proveedores pr ON p.id_proveedor = pr.id
        WHERE p.stock_actual <= p.stock_minimo
        ORDER BY (p.stock_actual - p.stock_minimo) ASC, p.stock_actual ASC;
        """
    )
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows
