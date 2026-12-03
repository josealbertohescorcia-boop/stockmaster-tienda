"""
config.py - Configuración centralizada de StockMaster

Este archivo concentra los valores principales del negocio y del sistema
en un solo lugar para que sea sencillo adaptarlos a cualquier tienda real
(o modificarlos durante una demostración).
"""

import os

# Rutas principales del proyecto
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "inventario.db")

# Datos por defecto de la tienda (se pueden editar también desde la interfaz)
DEFAULT_STORE_NAME = "Mi Tienda de Abarrotes"
DEFAULT_OWNER_OR_USER = "Encargado de Tienda"

# Reglas de negocio por defecto
DEFAULT_IVA_RATE = 0.16          # 16% de IVA (cambiar a 0.0 si la tienda no desglosa IVA)
DEFAULT_STOCK_MINIMO = 5         # Punto de reorden sugerido al crear un producto nuevo
DEFAULT_LOCATION = "Mostrador / Estante 1"

# Metadatos académicos del proyecto
APP_NAME = "StockMaster"
APP_VERSION = "1.1"
COURSE_NAME = "Algoritmos y Programación"
PROFESSOR_NAME = "D. C. C. Alejandro Estrada Padilla"
AUTHOR_NAME = "José Alberto Hernández Escorcia"
REPO_URL = "https://github.com/josealbertohescorcia-boop/stockmaster-tienda"
