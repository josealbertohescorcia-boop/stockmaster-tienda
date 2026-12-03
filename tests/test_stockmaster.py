"""
tests/test_stockmaster.py - Pruebas unitarias automatizadas para StockMaster

Ejecutar desde la raíz del repositorio con:
    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import database
from utils.helpers import (
    export_inventory_csv,
    export_movements_csv,
    export_sales_csv,
    generate_receipt_text,
)


class StockMasterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self.temp_dir.name, "test_inventario.db")
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_initial_seed_and_alerts(self):
        products = database.get_products()
        self.assertGreaterEqual(len(products), 16)
        alerts = database.get_low_stock_alerts()
        self.assertEqual(len(alerts), 3)

    def test_unique_sku_and_negative_validations(self):
        ok, _ = database.create_product(
            sku="TST-001",
            nombre="Producto Prueba",
            id_categoria=1,
            id_proveedor=1,
            precio_compra=10.0,
            precio_venta=15.0,
            stock_inicial=5,
            stock_minimo=2,
            ubicacion="Estante 1",
        )
        self.assertTrue(ok)

        # SKU duplicado (sin importar minúsculas)
        ok_dup, msg_dup = database.create_product(
            sku="tst-001",
            nombre="Otro Producto",
            id_categoria=1,
            id_proveedor=1,
            precio_compra=10.0,
            precio_venta=15.0,
            stock_inicial=0,
            stock_minimo=2,
            ubicacion="Estante 1",
        )
        self.assertFalse(ok_dup)
        self.assertIn("SKU", msg_dup)

        # Precio o stock negativo
        ok_neg, _ = database.create_product(
            sku="TST-NEG",
            nombre="Producto Negativo",
            id_categoria=1,
            id_proveedor=1,
            precio_compra=-5.0,
            precio_venta=10.0,
            stock_inicial=0,
            stock_minimo=1,
            ubicacion="Estante 1",
        )
        self.assertFalse(ok_neg)

    def test_prevent_negative_stock_and_allow_zero_adjustment(self):
        ok, _ = database.create_product(
            sku="TST-STK",
            nombre="Galletas Test",
            id_categoria=1,
            id_proveedor=1,
            precio_compra=8.0,
            precio_venta=12.0,
            stock_inicial=4,
            stock_minimo=2,
            ubicacion="Góndola 1",
        )
        self.assertTrue(ok)
        prod = database.get_product_by_sku("TST-STK")

        # Intentar sacar más de lo disponible
        ok_out, msg_out = database.register_movement(
            product_id=prod["id"],
            tipo="SALIDA",
            cantidad=10,
            costo_unitario=8.0,
            motivo="Merma prueba",
        )
        self.assertFalse(ok_out)
        self.assertIn("insuficiente", msg_out.lower())
        self.assertEqual(database.get_product_by_id(prod["id"])["stock_actual"], 4)

        # Ajuste físico a 0 debe funcionar correctamente
        ok_adj, _ = database.register_movement(
            product_id=prod["id"],
            tipo="AJUSTE",
            cantidad=0,
            costo_unitario=8.0,
            motivo="Conteo físico en cero",
        )
        self.assertTrue(ok_adj)
        self.assertEqual(database.get_product_by_id(prod["id"])["stock_actual"], 0)

    def test_delete_protection_with_movements_and_sales(self):
        # Producto sin stock inicial ni movimientos sí se puede borrar
        ok, _ = database.create_product(
            sku="TST-DEL-OK",
            nombre="Borrable",
            id_categoria=1,
            id_proveedor=1,
            precio_compra=5.0,
            precio_venta=8.0,
            stock_inicial=0,
            stock_minimo=1,
            ubicacion="Estante 1",
        )
        self.assertTrue(ok)
        p_del = database.get_product_by_sku("TST-DEL-OK")
        ok_rm, _ = database.delete_product(p_del["id"])
        self.assertTrue(ok_rm)

        # Producto con movimiento inicial no se debe borrar
        ok2, _ = database.create_product(
            sku="TST-DEL-NO",
            nombre="Protegido Kardex",
            id_categoria=1,
            id_proveedor=1,
            precio_compra=5.0,
            precio_venta=8.0,
            stock_inicial=3,
            stock_minimo=1,
            ubicacion="Estante 1",
        )
        self.assertTrue(ok2)
        p_keep = database.get_product_by_sku("TST-DEL-NO")
        ok_rm2, msg_rm2 = database.delete_product(p_keep["id"])
        self.assertFalse(ok_rm2)
        self.assertIn("Kardex", msg_rm2)

        # Producto vendido tampoco se debe borrar
        ok_sale, _, _ = database.process_sale([{"id": p_keep["id"], "cantidad": 1}])
        self.assertTrue(ok_sale)
        ok_rm3, msg_rm3 = database.delete_product(p_keep["id"])
        self.assertFalse(ok_rm3)
        self.assertIn("ventas", msg_rm3.lower())

    def test_atomic_sale_rollback_and_configurable_store_receipt(self):
        ok_cfg, _ = database.update_store_settings("Tienda Don Pepe", "Don Pepe", 0.0)
        self.assertTrue(ok_cfg)

        p1 = database.get_product_by_sku("AB-001")
        p2 = database.get_product_by_sku("HI-501")  # stock inicial = 2
        stock_p1_before = p1["stock_actual"]

        # Venta con segundo artículo sin stock suficiente -> rollback completo
        ok_fail, _, _ = database.process_sale(
            [
                {"id": p1["id"], "cantidad": 2},
                {"id": p2["id"], "cantidad": 99},
            ]
        )
        self.assertFalse(ok_fail)
        self.assertEqual(
            database.get_product_by_id(p1["id"])["stock_actual"],
            stock_p1_before,
        )

        # Dos ventas consecutivas rápidas generan folios únicos y usan IVA 0%
        ok_s1, _, rec1 = database.process_sale([{"id": p1["id"], "cantidad": 1}])
        ok_s2, _, rec2 = database.process_sale([{"id": p1["id"], "cantidad": 1}])
        self.assertTrue(ok_s1)
        self.assertTrue(ok_s2)
        self.assertNotEqual(rec1["folio"], rec2["folio"])
        self.assertEqual(rec1["iva"], 0.0)

        ticket = generate_receipt_text(rec1)
        self.assertIn("Tienda Don Pepe", ticket)
        self.assertIn("IVA (0%)", ticket)

    def test_csv_exports(self):
        inv_csv = os.path.join(self.temp_dir.name, "inv.csv")
        mov_csv = os.path.join(self.temp_dir.name, "mov.csv")
        sal_csv = os.path.join(self.temp_dir.name, "sal.csv")

        p1 = database.get_product_by_sku("AB-001")
        database.process_sale([{"id": p1["id"], "cantidad": 1}])

        self.assertTrue(export_inventory_csv(database.get_products(), inv_csv))
        self.assertTrue(export_movements_csv(database.get_movements(), mov_csv))
        self.assertTrue(export_sales_csv(database.get_recent_sales(), sal_csv))
        self.assertTrue(os.path.exists(inv_csv))
        self.assertTrue(os.path.exists(mov_csv))
        self.assertTrue(os.path.exists(sal_csv))


if __name__ == "__main__":
    unittest.main()
