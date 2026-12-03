"""
main_window.py - Ventana Principal y Controlador de Navegación de StockMaster
"""

import tkinter as tk
from tkinter import ttk, messagebox
import datetime

import config
import database
from ui.dashboard_view import DashboardView
from ui.inventory_view import InventoryView
from ui.movements_view import MovementsView
from ui.pos_view import POSView
from ui.suppliers_view import SuppliersView
from ui.reports_view import ReportsView


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{config.APP_NAME} v{config.APP_VERSION} | Control de Inventario para Tienda")
        self.geometry("1160x730")
        self.minsize(980, 620)

        self._center_window(1160, 730)
        self._setup_styles()
        self._build_header()
        self._build_body()
        self._build_statusbar()

        self.refresh_store_header()
        self.show_view("dashboard")
        self._schedule_clock_update()

    def _center_window(self, width, height):
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _setup_styles(self):
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        self.style.configure(".", font=("Helvetica", 10), background="#F8FAFC")
        self.style.configure("TFrame", background="#F8FAFC")
        self.style.configure("TLabelframe", background="#F8FAFC")
        self.style.configure(
            "TLabelframe.Label",
            font=("Helvetica", 10, "bold"),
            foreground="#1E293B",
            background="#F8FAFC",
        )
        self.style.configure("TLabel", background="#F8FAFC", foreground="#1E293B")
        self.style.configure("TButton", font=("Helvetica", 9, "bold"), padding=6)

        self.style.configure(
            "Treeview",
            font=("Helvetica", 9),
            rowheight=26,
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
            foreground="#1E293B",
        )
        self.style.configure(
            "Treeview.Heading",
            font=("Helvetica", 9, "bold"),
            background="#E2E8F0",
            foreground="#1E293B",
            padding=5,
        )
        self.style.map(
            "Treeview",
            background=[("selected", "#2563EB")],
            foreground=[("selected", "#FFFFFF")],
        )

    def _build_header(self):
        header = tk.Frame(self, bg="#1E3A8A", height=70, padx=20, pady=10)
        header.pack(fill="x", side="top")

        info_frame = tk.Frame(header, bg="#1E3A8A")
        info_frame.pack(side="left", fill="y")

        self.lbl_app = tk.Label(
            info_frame,
            text=f"🏪 {config.APP_NAME}",
            font=("Helvetica", 16, "bold"),
            fg="#FFFFFF",
            bg="#1E3A8A",
        )
        self.lbl_app.pack(anchor="w")

        self.lbl_sub = tk.Label(
            info_frame,
            text="Sistema de Control de Almacén, Kardex y Ventas para Tienda",
            font=("Helvetica", 9),
            fg="#93C5FD",
            bg="#1E3A8A",
        )
        self.lbl_sub.pack(anchor="w")

        right_meta = tk.Frame(header, bg="#1E3A8A")
        right_meta.pack(side="right", fill="y")

        self.btn_alert_badge = tk.Button(
            right_meta,
            text="⚠️ 0 Alertas de Stock",
            font=("Helvetica", 9, "bold"),
            bg="#DC2626",
            fg="white",
            activebackground="#B91C1C",
            activeforeground="white",
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._on_alert_click,
        )
        self.btn_alert_badge.pack(side="right", padx=(10, 0))

        self.lbl_user = tk.Label(
            right_meta,
            text=f"👤 {config.DEFAULT_OWNER_OR_USER}",
            font=("Helvetica", 9, "bold"),
            fg="#FFFFFF",
            bg="#1E3A8A",
        )
        self.lbl_user.pack(side="right", padx=10)

    def _build_body(self):
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(body, bg="#0F172A", width=220, padx=10, pady=15)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        lbl_nav = tk.Label(
            self.sidebar,
            text="MÓDULOS DEL SISTEMA",
            font=("Helvetica", 8, "bold"),
            fg="#64748B",
            bg="#0F172A",
        )
        lbl_nav.pack(anchor="w", pady=(0, 10), padx=5)

        self.nav_buttons = {}
        modules = [
            ("📊 Panel de Control", "dashboard"),
            ("📦 Inventario de Tienda", "inventario"),
            ("🔄 Kardex / Movimientos", "movimientos"),
            ("🛒 Despacho / Punto Venta", "pos"),
            ("👥 Proveedores & Cat.", "proveedores"),
            ("📈 Reportes Financieros", "reportes"),
        ]

        for label, key in modules:
            btn = tk.Button(
                self.sidebar,
                text=label,
                font=("Helvetica", 10),
                fg="#E2E8F0",
                bg="#1E293B",
                activebackground="#2563EB",
                activeforeground="#FFFFFF",
                anchor="w",
                relief="flat",
                padx=12,
                pady=10,
                cursor="hand2",
                command=lambda k=key: self.show_view(k),
            )
            btn.pack(fill="x", pady=3)
            self.nav_buttons[key] = btn

        sep = tk.Frame(self.sidebar, bg="#334155", height=1)
        sep.pack(fill="x", pady=15)

        btn_about = tk.Button(
            self.sidebar,
            text="ℹ️ Información del Proyecto",
            font=("Helvetica", 9),
            fg="#94A3B8",
            bg="#0F172A",
            activebackground="#334155",
            activeforeground="#FFFFFF",
            relief="flat",
            anchor="w",
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._show_about_dialog,
        )
        btn_about.pack(fill="x", side="bottom", pady=2)

        btn_settings = tk.Button(
            self.sidebar,
            text="⚙️ Configurar Tienda",
            font=("Helvetica", 9),
            fg="#CBD5E1",
            bg="#0F172A",
            activebackground="#334155",
            activeforeground="#FFFFFF",
            relief="flat",
            anchor="w",
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._open_store_settings_dialog,
        )
        btn_settings.pack(fill="x", side="bottom", pady=2)

        self.content_area = ttk.Frame(body)
        self.content_area.pack(side="right", fill="both", expand=True)

        self.views = {
            "dashboard": DashboardView(self.content_area, self),
            "inventario": InventoryView(self.content_area, self),
            "movimientos": MovementsView(self.content_area, self),
            "pos": POSView(self.content_area, self),
            "proveedores": SuppliersView(self.content_area, self),
            "reportes": ReportsView(self.content_area, self),
        }

    def _build_statusbar(self):
        self.statusbar = tk.Frame(self, bg="#E2E8F0", height=24, padx=15)
        self.statusbar.pack(fill="x", side="bottom")

        self.lbl_status_db = tk.Label(
            self.statusbar,
            text="🟢 Base de Datos: SQLite Local Conectada (data/inventario.db)",
            font=("Helvetica", 8),
            fg="#334155",
            bg="#E2E8F0",
        )
        self.lbl_status_db.pack(side="left")

        self.lbl_status_time = tk.Label(
            self.statusbar,
            text=datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
            font=("Helvetica", 8),
            fg="#64748B",
            bg="#E2E8F0",
        )
        self.lbl_status_time.pack(side="right")

    def _schedule_clock_update(self):
        self.lbl_status_time.config(
            text=datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        )
        self.after(30000, self._schedule_clock_update)

    def refresh_store_header(self):
        settings = database.get_store_settings()
        self.lbl_app.config(text=f"🏪 {config.APP_NAME} — {settings['store_name']}")
        self.lbl_user.config(text=f"👤 Responsable: {settings['owner_name']}")

    def show_view(self, view_key, action=None):
        """Cambia dinámicamente la vista mostrada en el área central."""
        if view_key not in self.views:
            return

        for v in self.views.values():
            v.pack_forget()

        for k, btn in self.nav_buttons.items():
            if k == view_key:
                btn.config(bg="#2563EB", fg="#FFFFFF", font=("Helvetica", 10, "bold"))
            else:
                btn.config(bg="#1E293B", fg="#E2E8F0", font=("Helvetica", 10))

        view = self.views[view_key]
        view.pack(fill="both", expand=True)
        view.refresh()

        if view_key == "inventario" and action == "nuevo":
            view.open_new_product_dialog()
        elif view_key == "movimientos" and action == "entrada":
            view.open_movement_dialog("ENTRADA")
        elif view_key == "movimientos" and action == "salida":
            view.open_movement_dialog("SALIDA")

    def update_alert_badge(self, alert_count):
        if alert_count > 0:
            self.btn_alert_badge.config(
                text=f"⚠️ {alert_count} Stock Crítico", bg="#DC2626"
            )
        else:
            self.btn_alert_badge.config(text="✅ Inventario Óptimo", bg="#059669")

    def _on_alert_click(self):
        self.show_view("inventario")
        inv_view = self.views["inventario"]
        inv_view.var_low_stock.set(True)
        inv_view.apply_filters()

    def refresh_dashboard(self):
        self.views["dashboard"].refresh()

    def refresh_inventory(self):
        self.views["inventario"].refresh()

    def refresh_movements(self):
        self.views["movimientos"].refresh()

    def refresh_pos(self):
        self.views["pos"].refresh()

    def _open_store_settings_dialog(self):
        StoreSettingsDialog(self, on_save=self._on_settings_saved)

    def _on_settings_saved(self):
        self.refresh_store_header()
        self.refresh_pos()

    def _show_about_dialog(self):
        settings = database.get_store_settings()
        msg = (
            f"{config.APP_NAME} v{config.APP_VERSION} - Control de Almacén para Tienda\n\n"
            f"• Tienda configurada: {settings['store_name']}\n"
            f"• Asignatura: {config.COURSE_NAME}\n"
            f"• Docente: {config.PROFESSOR_NAME}\n"
            f"• Autor: {config.AUTHOR_NAME}\n"
            f"• Repositorio: {config.REPO_URL}\n\n"
            "• Tecnología: Python 3 + Tkinter + SQLite3 (0 dependencias externas)\n"
            "• Reglas de integridad: SKU único, sin stock negativo, bloqueo de borrado con historial."
        )
        messagebox.showinfo("Información del Proyecto", msg, parent=self)


class StoreSettingsDialog(tk.Toplevel):
    """Permite adaptar el nombre de la tienda, responsable e IVA sin editar código."""

    def __init__(self, parent, on_save=None):
        super().__init__(parent)
        self.title("⚙️ Configurar Datos de la Tienda")
        self.geometry("430x250")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.on_save = on_save

        settings = database.get_store_settings()

        main = ttk.Frame(self, padding=20)
        main.pack(fill="both", expand=True)
        pad = {"padx": 8, "pady": 6}

        ttk.Label(main, text="Nombre de la Tienda: *").grid(row=0, column=0, sticky="w", **pad)
        self.e_store = ttk.Entry(main, width=28)
        self.e_store.insert(0, settings["store_name"])
        self.e_store.grid(row=0, column=1, sticky="w", **pad)

        ttk.Label(main, text="Persona Responsable:").grid(row=1, column=0, sticky="w", **pad)
        self.e_owner = ttk.Entry(main, width=28)
        self.e_owner.insert(0, settings["owner_name"])
        self.e_owner.grid(row=1, column=1, sticky="w", **pad)

        ttk.Label(main, text="Tasa de IVA (ej. 0.16 o 0):").grid(row=2, column=0, sticky="w", **pad)
        self.e_iva = ttk.Entry(main, width=15)
        self.e_iva.insert(0, str(settings["iva_rate"]))
        self.e_iva.grid(row=2, column=1, sticky="w", **pad)

        btn_box = ttk.Frame(main)
        btn_box.grid(row=3, column=0, columnspan=2, pady=(18, 0))
        ttk.Button(btn_box, text="💾 Guardar", command=self.save).pack(side="left", padx=8)
        ttk.Button(btn_box, text="Cancelar", command=self.destroy).pack(side="left", padx=8)

    def save(self):
        try:
            iva = float(self.e_iva.get().strip())
        except ValueError:
            messagebox.showwarning(
                "Valor Inválido",
                "La tasa de IVA debe ser un número decimal (ejemplo: 0.16 o 0).",
                parent=self,
            )
            return

        ok, msg = database.update_store_settings(
            self.e_store.get(),
            self.e_owner.get(),
            iva,
        )
        if ok:
            messagebox.showinfo("Guardado", msg, parent=self)
            if self.on_save:
                self.on_save()
            self.destroy()
        else:
            messagebox.showerror("Error", msg, parent=self)
