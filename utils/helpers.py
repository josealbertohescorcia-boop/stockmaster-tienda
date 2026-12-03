"""
helpers.py - Utilidades, formateadores y exportadores CSV para StockMaster
"""

import csv
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

import config


def format_currency(amount: Optional[float]) -> str:
    """Formatea una cantidad numérica a moneda con dos decimales ($ #,##0.00)."""
    if amount is None:
        return "$0.00"
    try:
        return f"${float(amount):,.2f}"
    except (ValueError, TypeError):
        return "$0.00"


def format_date(date_str: Optional[str]) -> str:
    """Convierte cadenas de fecha ISO/SQLite a formato 'DD/MM/AAAA HH:MM'."""
    if not date_str:
        return "-"
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(date_str)


def export_inventory_csv(products: List[Dict[str, Any]], filepath: str) -> bool:
    """Exporta el catálogo de productos actual a un archivo CSV compatible con Excel."""
    try:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ID", "SKU / Código", "Nombre del Producto", "Categoría",
                "Proveedor", "Costo de Compra", "Precio de Venta",
                "Stock Actual", "Stock Mínimo", "Valor en Almacén", "Ubicación",
            ])
            for p in products:
                costo = float(p.get("precio_compra", 0.0) or 0.0)
                stock = int(p.get("stock_actual", 0) or 0)
                valor_total = costo * stock
                writer.writerow([
                    p.get("id"),
                    p.get("sku"),
                    p.get("nombre"),
                    p.get("categoria_nombre") or "Sin categoría",
                    p.get("proveedor_nombre") or "Sin proveedor",
                    f"{costo:.2f}",
                    f"{float(p.get('precio_venta', 0.0) or 0.0):.2f}",
                    stock,
                    p.get("stock_minimo", 0),
                    f"{valor_total:.2f}",
                    p.get("ubicacion", ""),
                ])
        return True
    except Exception as e:
        print(f"Error exportando inventario a CSV: {e}")
        return False


def export_movements_csv(movements: List[Dict[str, Any]], filepath: str) -> bool:
    """Exporta el historial de movimientos (Kardex) a un archivo CSV."""
    try:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ID", "Fecha", "Tipo", "SKU", "Producto",
                "Cantidad", "Costo Unitario", "Motivo / Detalle", "Usuario",
            ])
            for m in movements:
                writer.writerow([
                    m.get("id"),
                    m.get("fecha_movimiento"),
                    m.get("tipo"),
                    m.get("sku"),
                    m.get("producto_nombre"),
                    m.get("cantidad"),
                    f"{float(m.get('costo_unitario', 0.0) or 0.0):.2f}",
                    m.get("motivo"),
                    m.get("usuario"),
                ])
        return True
    except Exception as e:
        print(f"Error exportando movimientos: {e}")
        return False


def export_sales_csv(sales: List[Dict[str, Any]], filepath: str) -> bool:
    """Exporta el historial de ventas a un archivo CSV compatible con Excel."""
    try:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "ID", "Folio", "Fecha", "Líneas de Artículos",
                "Subtotal", "IVA", "Total", "Método de Pago",
            ])
            for s in sales:
                writer.writerow([
                    s.get("id"),
                    s.get("folio"),
                    s.get("fecha_venta"),
                    s.get("total_articulos"),
                    f"{float(s.get('subtotal', 0.0) or 0.0):.2f}",
                    f"{float(s.get('iva', 0.0) or 0.0):.2f}",
                    f"{float(s.get('total', 0.0) or 0.0):.2f}",
                    s.get("metodo_pago"),
                ])
        return True
    except Exception as e:
        print(f"Error exportando ventas: {e}")
        return False


def generate_receipt_text(receipt_data: Dict[str, Any], store_name: Optional[str] = None) -> str:
    """Genera el texto formateado de un ticket de salida / comprobante de venta."""
    resolved_store = (
        store_name
        or receipt_data.get("store_name")
        or config.DEFAULT_STORE_NAME
    )
    iva_rate = float(receipt_data.get("iva_rate", config.DEFAULT_IVA_RATE))
    iva_pct = int(round(iva_rate * 100))

    lines = [
        "=" * 44,
        resolved_store[:44].center(44),
        "SISTEMA DE GESTION DE ALMACEN E INVENTARIO".center(44),
        "COMPROBANTE DE DESPACHO / VENTA".center(44),
        "=" * 44,
        f"Folio: {receipt_data.get('folio')}",
        f"Fecha: {receipt_data.get('fecha')}",
        f"Método de Pago: {receipt_data.get('metodo_pago')}",
        "-" * 44,
        f"{'CANT':<5} {'DESCRIPCIÓN':<24} {'PRECIO':>6} {'TOTAL':>7}",
        "-" * 44,
    ]

    for item in receipt_data.get("items", []):
        nombre = item["nombre"]
        if len(nombre) > 22:
            nombre = nombre[:21] + "."
        sub = item["cantidad"] * item["precio_venta"]
        lines.append(
            f"{item['cantidad']:<5} {nombre:<24} ${item['precio_venta']:>5.2f} ${sub:>6.2f}"
        )

    lines.extend([
        "-" * 44,
        f"{'Subtotal:':<30} {format_currency(receipt_data.get('subtotal')):>13}",
        f"{f'IVA ({iva_pct}%):':<30} {format_currency(receipt_data.get('iva')):>13}",
        f"{'TOTAL A PAGAR:':<30} {format_currency(receipt_data.get('total')):>13}",
        "=" * 44,
        "¡Gracias por su preferencia!".center(44),
        "Conserve este ticket para aclaraciones".center(44),
        "=" * 44,
    ])
    return "\n".join(lines)
