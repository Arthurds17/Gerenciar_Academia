"""Interface gráfica Tkinter (POO) com múltiplas janelas: Login, Config MySQL e Principal."""

from __future__ import annotations

import tkinter as tk
import traceback
from tkinter import messagebox, ttk
from typing import Callable, Optional

from config import APP_TITLE, APP_VERSION, COLORS, DatabaseConfig, load_db_config, save_db_config
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import Usuario
from views import (
    AlunosView,
    DashboardView,
    InstrutoresView,
    PagamentosView,
    PlanosView,
    SistemaView,
    TreinosView,
)
from views.base import BaseView, center_window


def configure_styles(root: tk.Misc) -> None:
    """Configura tema moderno e estilos globais dos widgets ttk."""
    style = ttk.Style(root)
    available = style.theme_names()
    if "clam" in available:
        style.theme_use("clam")

    style.configure("Workspace.TFrame", background=COLORS["bg"])
    style.configure("TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=("Segoe UI", 9))
    style.configure("TCheckbutton", background=COLORS["surface"], foreground=COLORS["text"], font=("Segoe UI", 9))
    style.configure("TEntry", padding=(6, 5), font=("Segoe UI", 9))
    style.configure("TCombobox", padding=(5, 4), font=("Segoe UI", 9))

    style.configure(
        "Treeview",
        background="#FFFFFF",
        foreground=COLORS["text"],
        fieldbackground="#FFFFFF",
        rowheight=28,
        font=("Segoe UI", 9),
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background="#E2E8F0",
        foreground=COLORS["text"],
        font=("Segoe UI", 9, "bold"),
        padding=(6, 6),
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["secondary"])],
        foreground=[("selected", "#FFFFFF")],
    )
    style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        padding=(12, 7),
        font=("Segoe UI", 9, "bold"),
        background="#E2E8F0",
        foreground=COLORS["text"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["surface"])],
        foreground=[("selected", COLORS["primary_dark"])],
    )


class ConfigMySQLDialog(tk.Toplevel):
    """Janela secundária (modal) para configurar modo Embutido (SQLite) ou Servidor MySQL."""

    MODES = [
        ("auto", "Automático (usa MySQL se ativo; senão Banco Local Embutido)"),
        ("sqlite", "Banco Local Embutido (academia.db — dentro do app, sem senha)"),
        ("mysql", "Servidor MySQL (exige MySQL Server ativo)"),
    ]

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        logger: Logger,
        on_configured: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.logger = logger
        self.on_configured = on_configured
        self.title("Configuração do Banco de Dados")
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        cfg = db.config
        self._backend_var = tk.StringVar(value=cfg.backend or "auto")
        self._host_var = tk.StringVar(value=cfg.host)
        self._port_var = tk.StringVar(value=str(cfg.port))
        self._user_var = tk.StringVar(value=cfg.user)
        self._pass_var = tk.StringVar(value=cfg.password)
        self._db_var = tk.StringVar(value=cfg.database)
        self._status_var = tk.StringVar(
            value="No modo Automático ou Embutido, o app já funciona sem servidor externo."
        )
        self._mysql_entries: list[ttk.Entry] = []

        self._build_ui()
        self._toggle_mysql_fields()
        center_window(self, 480, 560)

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["sidebar"], height=56)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text="⚙️ Configurar Banco de Dados (Local / MySQL)",
            bg=COLORS["sidebar"],
            fg=COLORS["text_light"],
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left", padx=18)

        card = BaseView.make_card(self)
        card.pack(fill="both", expand=True, padx=16, pady=14)

        form = tk.Frame(card, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, padx=16, pady=12)
        form.grid_columnconfigure(0, weight=2)
        form.grid_columnconfigure(1, weight=1)

        mode_box = tk.Frame(form, bg=COLORS["bg"], highlightbackground=COLORS["border"], highlightthickness=1)
        mode_box.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        tk.Label(
            mode_box,
            text="Modo de Armazenamento:",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", padx=10, pady=(6, 2))
        for val, label in self.MODES:
            rb = tk.Radiobutton(
                mode_box,
                text=label,
                variable=self._backend_var,
                value=val,
                command=self._toggle_mysql_fields,
                bg=COLORS["bg"],
                fg=COLORS["text"],
                activebackground=COLORS["bg"],
                font=("Segoe UI", 9),
                anchor="w",
            )
            rb.pack(fill="x", padx=8, pady=1)
        tk.Frame(mode_box, bg=COLORS["bg"], height=4).pack()

        e_host = BaseView.add_labeled_field(
            form, "Host MySQL", 1, lambda p: ttk.Entry(p, textvariable=self._host_var), column=0, padx=(0, 6)
        )
        e_port = BaseView.add_labeled_field(
            form, "Porta", 1, lambda p: ttk.Entry(p, textvariable=self._port_var), column=1, padx=(6, 0)
        )
        e_user = BaseView.add_labeled_field(
            form, "Usuário MySQL", 2, lambda p: ttk.Entry(p, textvariable=self._user_var), colspan=2, padx=(0, 0)
        )
        e_pass = BaseView.add_labeled_field(
            form, "Senha MySQL", 3, lambda p: ttk.Entry(p, textvariable=self._pass_var, show="*"), colspan=2, padx=(0, 0)
        )
        e_db = BaseView.add_labeled_field(
            form, "Nome do Banco MySQL", 4, lambda p: ttk.Entry(p, textvariable=self._db_var), colspan=2, padx=(0, 0)
        )
        self._mysql_entries = [e_host, e_port, e_user, e_pass, e_db]

        tk.Label(
            form,
            textvariable=self._status_var,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 9),
            wraplength=410,
            justify="left",
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 10))

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=6, column=0, columnspan=2, sticky="ew")
        BaseView.make_button(btns, "🔍 Testar Conexão", self._test, variant="secondary").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        BaseView.make_button(btns, "💾 Salvar e Inicializar", self._save_and_init, variant="primary").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

    def _toggle_mysql_fields(self) -> None:
        state = "disabled" if self._backend_var.get() == "sqlite" else "normal"
        for entry in self._mysql_entries:
            entry.configure(state=state)

    def _build_config(self) -> DatabaseConfig:
        port_txt = self._port_var.get().strip()
        if not port_txt.isdigit():
            raise ValueError("A porta deve ser numérica (padrão: 3306).")
        return DatabaseConfig(
            backend=self._backend_var.get(),
            host=self._host_var.get().strip() or "localhost",
            port=int(port_txt),
            user=self._user_var.get().strip() or "root",
            password=self._pass_var.get(),
            database=self._db_var.get().strip() or "academia_db",
            sqlite_path=self.db.config.sqlite_path,
        )

    def _test(self) -> None:
        try:
            cfg = self._build_config()
            ok, msg = self.db.test_connection(cfg)
            self._status_var.set(msg)
            if ok:
                messagebox.showinfo("Teste de Banco", msg, parent=self)
            else:
                messagebox.showerror("Falha na Conexão", msg, parent=self)
        except ValueError as exc:
            messagebox.showwarning("Validação", str(exc), parent=self)

    def _save_and_init(self) -> None:
        try:
            cfg = self._build_config()
            self.db.disconnect()
            self.db.config = cfg
            self.db.initialize_database()
            save_db_config(cfg)
            if self.on_configured:
                self.on_configured()
            messagebox.showinfo(
                "Banco Configurado",
                f"Configuração salva! Modo ativo: {self.db.backend_label}",
                parent=self,
            )
            self.destroy()
        except (ValueError, DatabaseError) as exc:
            self._status_var.set(str(exc))
            messagebox.showerror("Erro ao configurar banco", str(exc), parent=self)


class LoginWindow(tk.Toplevel):
    """Janela de Autenticação (Janela 1 obrigatória)."""

    def __init__(self, app: "AppGUI") -> None:
        super().__init__(app.root)
        self.app = app
        self.title(f"Login — {APP_TITLE}")
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.app.quit_app)

        self._user_var = tk.StringVar(value="admin")
        self._pass_var = tk.StringVar()
        self._show_pass_var = tk.BooleanVar(value=False)
        self._db_status_var = tk.StringVar()

        self._build_ui()
        self.update_db_badge()
        center_window(self, 450, 560)

    def _build_ui(self) -> None:
        # Banner superior
        banner = tk.Frame(self, bg=COLORS["sidebar"], height=120)
        banner.pack(fill="x")
        banner.pack_propagate(False)

        tk.Label(
            banner,
            text="🏋️  IronPulse Academy",
            bg=COLORS["sidebar"],
            fg=COLORS["primary"],
            font=("Segoe UI", 18, "bold"),
        ).pack(pady=(24, 4))
        tk.Label(
            banner,
            text="Sistema de Gerenciamento de Academia",
            bg=COLORS["sidebar"],
            fg=COLORS["text_light"],
            font=("Segoe UI", 10),
        ).pack()

        # Cartão de Login
        card = BaseView.make_card(self)
        card.pack(fill="both", expand=True, padx=22, pady=18)

        body = tk.Frame(card, bg=COLORS["surface"])
        body.pack(fill="both", expand=True, padx=22, pady=18)

        tk.Label(
            body,
            text="Acesso ao Sistema",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")

        self._badge_lbl = tk.Label(
            body,
            textvariable=self._db_status_var,
            bg=COLORS["badge_paid_bg"],
            fg=COLORS["badge_paid_fg"],
            font=("Segoe UI", 9, "bold"),
            padx=8,
            pady=4,
        )
        self._badge_lbl.pack(fill="x", pady=(8, 14))

        tk.Label(
            body, text="Usuário", bg=COLORS["surface"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", pady=(0, 3))
        user_entry = ttk.Entry(body, textvariable=self._user_var)
        user_entry.pack(fill="x", pady=(0, 12))
        user_entry.focus_set()

        tk.Label(
            body, text="Senha", bg=COLORS["surface"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", pady=(0, 3))
        self._pass_entry = ttk.Entry(body, textvariable=self._pass_var, show="*")
        self._pass_entry.pack(fill="x", pady=(0, 6))
        self._pass_entry.bind("<Return>", lambda _e: self._attempt_login())
        user_entry.bind("<Return>", lambda _e: self._pass_entry.focus_set())

        ttk.Checkbutton(
            body,
            text="Mostrar senha",
            variable=self._show_pass_var,
            command=self._toggle_password,
        ).pack(anchor="w", pady=(0, 14))

        BaseView.make_button(body, "🔐 Entrar no Sistema", self._attempt_login, variant="primary").pack(
            fill="x", pady=(0, 8)
        )
        BaseView.make_button(body, "⚙️ Configurar Banco (Local / MySQL)", self._open_config, variant="neutral").pack(
            fill="x"
        )

        tk.Label(
            body,
            text="Credenciais padrão: admin / admin123   |   recepcao / 123456",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 8),
        ).pack(side="bottom", pady=(10, 0))

    def _toggle_password(self) -> None:
        self._pass_entry.configure(show="" if self._show_pass_var.get() else "*")

    def update_db_badge(self) -> None:
        """Atualiza o indicador visual de conectividade com o banco ativo."""
        ok = self.app.ensure_database_ready(silent=True)
        if ok:
            if self.app.db.active_backend == "mysql":
                self._db_status_var.set(
                    f"● MySQL Conectado ({self.app.db.config.database}@{self.app.db.config.host})"
                )
            else:
                self._db_status_var.set(
                    "● Banco Local Embutido (academia.db) — Pronto para uso"
                )
            self._badge_lbl.configure(bg=COLORS["badge_paid_bg"], fg=COLORS["badge_paid_fg"])
        else:
            self._db_status_var.set("● Banco Desconectado — Clique em 'Configurar Banco'")
            self._badge_lbl.configure(bg=COLORS["badge_late_bg"], fg=COLORS["badge_late_fg"])

    def _open_config(self) -> None:
        ConfigMySQLDialog(self, self.app.db, self.app.logger, on_configured=self.update_db_badge)

    def _attempt_login(self) -> None:
        username = self._user_var.get().strip()
        password = self._pass_var.get()
        if not username or not password:
            messagebox.showwarning("Validação", "Informe usuário e senha para entrar.", parent=self)
            return

        if not self.app.ensure_database_ready(silent=False):
            return

        try:
            usuario = self.app.db.authenticate_user(username, password)
            if usuario is None:
                messagebox.showerror(
                    "Falha no Login",
                    "Usuário ou senha inválidos (ou conta desativada).",
                    parent=self,
                )
                self._pass_var.set("")
                self._pass_entry.focus_set()
                return
            self.app.open_main_window(usuario)
        except DatabaseError as exc:
            messagebox.showerror("Erro de Banco de Dados", str(exc), parent=self)


class MainWindow(tk.Toplevel):
    """Janela Principal da aplicação (Janela 2 obrigatória) com barra lateral e módulos."""

    NAV_ITEMS = [
        ("dashboard", "📊  Dashboard & Gráficos"),
        ("alunos", "👥  Alunos"),
        ("planos", "📋  Planos"),
        ("instrutores", "🧑‍🏫  Instrutores"),
        ("pagamentos", "💳  Mensalidades"),
        ("treinos", "🏋️  Treinos & Check-in"),
        ("sistema", "⚙️  Sistema & Logs"),
    ]

    def __init__(self, app: "AppGUI", current_user: Usuario) -> None:
        super().__init__(app.root)
        self.app = app
        self.current_user = current_user
        self.title(f"{APP_TITLE} — v{APP_VERSION}")
        self.configure(bg=COLORS["bg"])
        self.minsize(1080, 680)
        self.protocol("WM_DELETE_WINDOW", self.app.quit_app)

        self._nav_buttons: dict[str, tk.Button] = {}
        self._views: dict[str, BaseView] = {}
        self._active_key = "dashboard"
        self._header_title_var = tk.StringVar(value="Dashboard & Gráficos")

        self._build_ui()
        self.select_view("dashboard")
        center_window(self, 1300, 780)

    def _build_ui(self) -> None:
        # Sidebar esquerda
        sidebar = tk.Frame(self, bg=COLORS["sidebar"], width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["sidebar"], height=78)
        brand.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(
            brand,
            text="🏋️ IronPulse",
            bg=COLORS["sidebar"],
            fg=COLORS["primary"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")
        tk.Label(
            brand,
            text="Gerenciador de Academia",
            bg=COLORS["sidebar"],
            fg="#94A3B8",
            font=("Segoe UI", 9),
        ).pack(anchor="w")

        tk.Frame(sidebar, bg="#334155", height=1).pack(fill="x", padx=14, pady=(0, 10))

        for key, label in self.NAV_ITEMS:
            btn = tk.Button(
                sidebar,
                text=label,
                anchor="w",
                command=lambda k=key: self.select_view(k),
                bg=COLORS["sidebar"],
                fg=COLORS["text_light"],
                activebackground=COLORS["sidebar_hover"],
                activeforeground="#FFFFFF",
                relief="flat",
                bd=0,
                cursor="hand2",
                font=("Segoe UI", 10, "bold"),
                padx=16,
                pady=11,
            )
            btn.pack(fill="x", padx=10, pady=2)
            self._nav_buttons[key] = btn

        # Rodapé da sidebar com informações do banco ativo
        footer_text = (
            f"Motor: {self.app.db.backend_label}\n"
            f"Modo config: {self.app.db.config.backend.upper()}"
        )
        db_info = tk.Label(
            sidebar,
            text=footer_text,
            bg="#0F172A",
            fg="#94A3B8",
            font=("Segoe UI", 8),
            justify="left",
            padx=12,
            pady=10,
            wraplength=205,
        )
        db_info.pack(side="bottom", fill="x")

        # Área principal à direita
        right = tk.Frame(self, bg=COLORS["bg"])
        right.pack(side="left", fill="both", expand=True)

        # Barra superior
        topbar = tk.Frame(right, bg=COLORS["surface"], height=60)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)
        tk.Frame(right, bg=COLORS["border"], height=1).pack(fill="x")

        tk.Label(
            topbar,
            textvariable=self._header_title_var,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left", padx=20)

        BaseView.make_button(topbar, "🚪 Trocar Usuário", self.app.logout, variant="neutral").pack(
            side="right", padx=(6, 16)
        )
        BaseView.make_button(topbar, "🔄 Atualizar Tudo", self._refresh_all, variant="secondary").pack(
            side="right", padx=6
        )

        user_badge = tk.Label(
            topbar,
            text=f"👤 {self.current_user.nome_completo} ({self.current_user.perfil.upper()})",
            bg="#EFF6FF",
            fg=COLORS["secondary_dark"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
        )
        user_badge.pack(side="right", padx=8)

        # Container de views empilhadas
        self._content = tk.Frame(right, bg=COLORS["bg"])
        self._content.pack(fill="both", expand=True)
        self._content.grid_rowconfigure(0, weight=1)
        self._content.grid_columnconfigure(0, weight=1)

        view_classes = {
            "dashboard": DashboardView,
            "alunos": AlunosView,
            "planos": PlanosView,
            "instrutores": InstrutoresView,
            "pagamentos": PagamentosView,
            "treinos": TreinosView,
            "sistema": SistemaView,
        }
        for key, view_cls in view_classes.items():
            view = view_cls(
                self._content,
                db=self.app.db,
                logger=self.app.logger,
                current_user=self.current_user,
                on_data_changed=self._on_data_changed,
            )
            view.grid(row=0, column=0, sticky="nsew")
            self._views[key] = view

    def select_view(self, key: str) -> None:
        """Alterna o módulo visível e atualiza seus dados."""
        self._active_key = key
        for nav_key, btn in self._nav_buttons.items():
            if nav_key == key:
                btn.configure(bg=COLORS["sidebar_active"], fg="#FFFFFF")
            else:
                btn.configure(bg=COLORS["sidebar"], fg=COLORS["text_light"])

        for nav_key, label in self.NAV_ITEMS:
            if nav_key == key:
                self._header_title_var.set(label.strip())
                break

        view = self._views[key]
        view.tkraise()
        view.refresh()

    def _on_data_changed(self) -> None:
        """Atualiza o dashboard em segundo plano quando há alterações em outras telas."""
        if self._active_key != "dashboard":
            # Dashboard será atualizado automaticamente quando o usuário acessá-lo;
            # atualizamos sistema/logs se necessário
            pass

    def _refresh_all(self) -> None:
        """Recarrega os dados da tela ativa imediatamente."""
        self._views[self._active_key].refresh()


class AppGUI:
    """Controlador principal da aplicação Tkinter (ciclo de vida das janelas)."""

    def __init__(self, db: Optional[DatabaseManager] = None, logger: Optional[Logger] = None) -> None:
        """Inicializa root oculta, estilos, logger, banco e captura global de exceções."""
        self.logger = logger or Logger.get_instance()
        self.db = db or DatabaseManager(config=load_db_config(), logger=self.logger)

        self.root = tk.Tk()
        self.root.withdraw()
        configure_styles(self.root)
        self.root.report_callback_exception = self._handle_tk_exception  # type: ignore[method-assign]

        self.login_window: Optional[LoginWindow] = None
        self.main_window: Optional[MainWindow] = None

    def _handle_tk_exception(self, exc_type: type[BaseException], exc_value: BaseException, exc_tb: object) -> None:
        """Captura exceções não tratadas em callbacks Tkinter e registra em error.log."""
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))  # type: ignore[arg-type]
        self.logger.log_error(f"Erro não tratado na interface Tkinter:\n{tb_str}", context="AppGUI")
        messagebox.showerror(
            "Erro Inesperado",
            f"Ocorreu um erro inesperado na interface.\nOs detalhes foram gravados em error.log.\n\n{exc_value}",
        )

    def ensure_database_ready(self, silent: bool = False) -> bool:
        """Garante conexão ativa e esquema criado (MySQL ou SQLite embutido)."""
        if self.db.is_connected:
            return True
        try:
            self.db.initialize_database()
            return True
        except DatabaseError as exc:
            if not silent:
                messagebox.showerror(
                    "Configuração de Banco Necessária",
                    f"{exc}\n\nClique em 'Configurar Banco (Local / MySQL)' para usar o "
                    "Banco Local Embutido (sem servidor) ou ajustar as credenciais do MySQL.",
                    parent=self.login_window or self.root,
                )
            return False

    def start(self) -> None:
        """Inicia a aplicação abrindo a janela de Login e o loop Tkinter."""
        self.logger.log_info("Aplicação Gerenciador de Academia iniciada.", context="AppGUI")
        self.open_login_window()
        self.root.mainloop()

    def open_login_window(self) -> None:
        """Exibe a janela de Login fechando a principal caso exista."""
        if self.main_window is not None:
            self.main_window.destroy()
            self.main_window = None
        if self.login_window is not None:
            self.login_window.destroy()
        self.login_window = LoginWindow(self)

    def open_main_window(self, usuario: Usuario) -> None:
        """Fecha a janela de Login e abre a janela Principal autenticada."""
        if self.login_window is not None:
            self.login_window.destroy()
            self.login_window = None
        self.main_window = MainWindow(self, usuario)

    def logout(self) -> None:
        """Encerra a sessão atual e retorna à janela de Login."""
        self.logger.log_info("Usuário realizou logout.", context="Auth")
        self.open_login_window()

    def quit_app(self) -> None:
        """Finaliza conexão MySQL e encerra o loop principal com segurança."""
        self.db.disconnect()
        self.logger.log_info("Aplicação encerrada.", context="AppGUI")
        try:
            self.root.quit()
            self.root.destroy()
        except tk.TclError:
            pass
