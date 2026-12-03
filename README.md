# 🏪 StockMaster — Sistema de Control de Inventario y Ventas para Tienda

> **Asignatura:** Algoritmos y Programación  
> **Estudiante:** José Alberto Hernández Escorcia  
> **Docente:** D. C. C. Alejandro Estrada Padilla  
> **Repositorio Oficial:** `https://github.com/josealbertohescorcia-boop/stockmaster-tienda`

---

## 📋 Descripción General

**StockMaster** es una aplicación de escritorio en **Python + Tkinter + SQLite3** (sin dependencias externas) diseñada para que una tienda de abarrotes o comercio minorista lleve el control de su inventario, entradas/salidas de mercancía, alertas de stock bajo y registro de ventas en mostrador.

A partir de la retroalimentación académica recibida, el repositorio fue actualizado para:
1. **Hacer configurable el negocio:** El nombre de la tienda, responsable y tasa de IVA ya no están fijos en el código; se configuran desde `config.py` o directamente en la app con el botón **⚙️ Configurar Tienda**.
2. **Fortalecer las validaciones reales de datos:**
   - SKU único sin distinguir mayúsculas/minúsculas.
   - Bloqueo de precios, costos y existencias negativas.
   - Bloqueo de eliminación de productos que ya tengan **movimientos en Kardex** o **ventas históricas**.
   - Soporte correcto para ajustes físicos de inventario en `0` unidades (`AJUSTE`).
   - Generación de folios únicos con sufijo aleatorio para evitar colisiones.
   - Transacciones atómicas en ventas (si falla un artículo del carrito, se revierte toda la operación).
3. **Incluir pruebas unitarias automatizadas (`tests/test_stockmaster.py`):** Verificables en consola con `unittest`.
4. **Facilitar la explicación y modificación del código en presentación:** Constantes centralizadas en `config.py` y separación clara entre base de datos (`database.py`), utilidades (`utils/helpers.py`) y vistas (`ui/`).

---

## 🎯 Niveles de Alcance del Sistema

| Nivel | Qué incluye | Archivos principales |
| :--- | :--- | :--- |
| **Mínimo (Base defendible)** | Catálogo CRUD de productos con SKU único, entradas/salidas de inventario sin stock negativo, alertas de stock bajo y persistencia local en SQLite. | `config.py`, `database.py`, `ui/inventory_view.py`, `ui/movements_view.py` |
| **Esperado** | Tablero de resumen (KPIs), registro de ventas con carrito, validación de stock en tiempo real, comprobante digital y configuración de tienda/IVA. | `ui/dashboard_view.py`, `ui/pos_view.py`, `ui/main_window.py`, `utils/helpers.py` |
| **Ideal** | Directorio de proveedores/categorías, análisis económico de inventario, exportación a CSV (Excel) y suite de pruebas unitarias. | `ui/suppliers_view.py`, `ui/reports_view.py`, `tests/test_stockmaster.py` |

---

## 📁 Estructura del Repositorio

```text
stockmaster-tienda/
│
├── main.py                        # Arranque: inicializa la BD y abre la ventana principal
├── config.py                      # Configuración central (tienda por defecto, IVA, stock mínimo, metadatos)
├── database.py                    # Esquema SQLite3, validaciones, CRUD, Kardex y ventas atómicas
│
├── ui/
│   ├── main_window.py             # Ventana principal, barra lateral y diálogo de configuración de tienda
│   ├── dashboard_view.py          # Tarjetas KPI y tabla de productos en alerta crítica
│   ├── inventory_view.py          # Catálogo CRUD, filtros y estado de stock
│   ├── movements_view.py          # Registro de entradas, salidas y ajustes físicos (Kardex)
│   ├── pos_view.py                # Despacho / Punto de Venta con carrito y ticket
│   ├── suppliers_view.py          # Proveedores y categorías
│   └── reports_view.py            # Valuación de almacén y exportación a CSV
│
├── utils/
│   └── helpers.py                 # Formateo de moneda/fechas, generación de tickets y exportadores CSV
│
├── tests/
│   └── test_stockmaster.py        # Pruebas unitarias de reglas de negocio e integridad en BD
│
├── data/
│   └── inventario.db              # Base de datos SQLite local (se regenera automáticamente si se borra)
│
└── README.md
```

---

## 🚀 Cómo Ejecutar y Probar

### 1. Clonar el repositorio
```bash
git clone https://github.com/josealbertohescorcia-boop/stockmaster-tienda.git
cd stockmaster-tienda
```

### 2. Ejecutar la aplicación
Requiere únicamente **Python 3.10+** estándar (sin `pip install`):
```bash
python main.py
```

### 3. Ejecutar las pruebas automatizadas
```bash
python -m unittest discover -s tests -v
```
Las pruebas utilizan una base de datos temporal aislada (`tempfile`), por lo que no modifican los datos de `data/inventario.db`.

---

## 🛠️ Dónde Modificar Reglas Comunes (Guía Rápida)

- **Cambiar nombre de la tienda, responsable o IVA sin tocar código:** Botón **⚙️ Configurar Tienda** en la barra lateral izquierda (se guarda en la tabla `configuracion` de SQLite).
- **Cambiar valores iniciales por defecto (IVA, stock mínimo sugerido, ubicación):** Editar las constantes en [config.py](config.py).
- **Cambiar regla de borrado o validación de stock:** Funciones `delete_product`, `register_movement` y `process_sale` en [database.py](database.py).
- **Modificar formato del ticket impreso o columnas de CSV:** Funciones `generate_receipt_text` y `export_*_csv` en [utils/helpers.py](utils/helpers.py).

---

## 🤖 Uso de Inteligencia Artificial

Durante el desarrollo se utilizó asistencia de IA (modelos Gemini) como herramienta de apoyo para estructurar los módulos en Python/Tkinter, revisar consultas SQLite y redactar pruebas unitarias.  
Las reglas del negocio (SKU único, prevención de stock negativo, protección de historial en Kardex y ventas, configuración editable para tienda y validación manual mediante pruebas) fueron definidas, revisadas y verificadas en ejecución local.

---

## 🔒 Seguridad y Datos

- No existen contraseñas, tokens ni llaves de API en el código.
- Los productos, proveedores y movimientos iniciales en `_seed_initial_data` son datos ficticios de ejemplo para facilitar las pruebas iniciales del sistema.
