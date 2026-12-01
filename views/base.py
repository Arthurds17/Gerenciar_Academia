"""Classe base e componentes reutilizáveis para as telas Tkinter."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Iterable, Optional

from config import COLORS
from database import DatabaseManager
from logger import Logger
from models import Usuario


def center_window(win: tk.Misc, width: int, height: int) -> None:
    """Centraliza uma janela Tk/Toplevel na tela."""
    win.update_idletasks()
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = max((screen_w - width) // 2, 0)
    y = max((screen_h - height) // 2, 0)
    win.geometry(f"{width}x{height}+{x}+{y}")


class BaseView(ttk.Frame):
    """Classe base para módulos de tela do painel principal."""

    def __init__(
        self,
        parent: tk.Widget,
        db: DatabaseManager,
        logger: Logger,
        current_user: Usuario,
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        """Inicializa referências compartilhadas de banco, logger e usuário atual."""
        super().__init__(parent, style="Workspace.TFrame")
        self.db = db
        self.logger = logger
        self.current_user = current_user
        self.on_data_changed = on_data_changed

    def refresh(self) -> None:
        """Atualiza os dados exibidos na tela (sobrescrito pelas subclasses)."""

    def notify_change(self) -> None:
        """Notifica a janela principal quando os dados sofrem alteração."""
        if self.on_data_changed:
            self.on_data_changed()

    def show_error(self, title: str, message: str, exc: Optional[BaseException] = None) -> None:
        """Exibe erro amigável e registra detalhes no arquivo de log."""
        if exc is not None:
            self.logger.log_exception(f"{title}: {message}", exc, context=self.__class__.__name__)
        else:
            self.logger.log_error(f"{title}: {message}", context=self.__class__.__name__)
        messagebox.showerror(title, message, parent=self)

    def show_info(self, title: str, message: str) -> None:
        """Exibe mensagem informativa para o usuário."""
        messagebox.showinfo(title, message, parent=self)

    def show_warning(self, title: str, message: str) -> None:
        """Exibe alerta de validação ou atenção."""
        messagebox.showwarning(title, message, parent=self)

    def ask_confirm(self, title: str, message: str) -> bool:
        """Solicita confirmação antes de ações destrutivas."""
        return bool(messagebox.askyesno(title, message, parent=self))

    @staticmethod
    def make_card(parent: tk.Widget, title: str = "", padding: tuple[int, int] = (14, 12)) -> tk.Frame:
        """Cria um painel branco estilizado com borda sutil."""
        card = tk.Frame(
            parent,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
        )
        if title:
            header = tk.Frame(card, bg=COLORS["surface"])
            header.pack(fill="x", padx=padding[0], pady=(padding[1], 6))
            tk.Label(
                header,
                text=title,
                bg=COLORS["surface"],
                fg=COLORS["text"],
                font=("Segoe UI", 11, "bold"),
            ).pack(side="left")
            tk.Frame(card, bg=COLORS["border"], height=1).pack(fill="x", padx=padding[0], pady=(0, 8))
        return card

    @staticmethod
    def make_button(
        parent: tk.Widget,
        text: str,
        command: Callable[[], None],
        variant: str = "primary",
        width: Optional[int] = None,
    ) -> tk.Button:
        """Cria botão plano colorido com efeito hover consistente."""
        palette = {
            "primary": (COLORS["primary"], COLORS["primary_dark"], "#FFFFFF"),
            "secondary": (COLORS["secondary"], COLORS["secondary_dark"], "#FFFFFF"),
            "danger": (COLORS["danger"], COLORS["danger_dark"], "#FFFFFF"),
            "neutral": ("#E2E8F0", "#CBD5E1", COLORS["text"]),
            "warning": (COLORS["warning"], "#D97706", "#FFFFFF"),
        }
        bg, hover_bg, fg = palette.get(variant, palette["primary"])
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
        )
        if width is not None:
            btn.configure(width=width)
        btn.bind("<Enter>", lambda _e: btn.configure(bg=hover_bg))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
        return btn

    @staticmethod
    def build_treeview(
        parent: tk.Widget,
        columns: list[tuple[str, str, int, str]],
    ) -> ttk.Treeview:
        """Cria Treeview com scrollbars vertical/horizontal e listras alternadas."""
        container = tk.Frame(parent, bg=COLORS["surface"])
        container.pack(fill="both", expand=True)

        col_ids = [c[0] for c in columns]
        tree = ttk.Treeview(container, columns=col_ids, show="headings", selectmode="browse")

        for col_id, heading, width, anchor in columns:
            tree.heading(col_id, text=heading)
            tree.column(col_id, width=width, minwidth=max(45, width // 2), anchor=anchor)  # type: ignore[arg-type]

        vsb = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(container, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        tree.tag_configure("odd", background="#FFFFFF")
        tree.tag_configure("even", background=COLORS["row_alt"])
        tree.tag_configure("status_pago", background=COLORS["badge_paid_bg"], foreground=COLORS["badge_paid_fg"])
        tree.tag_configure("status_pendente", background=COLORS["badge_pending_bg"], foreground=COLORS["badge_pending_fg"])
        tree.tag_configure("status_atrasado", background=COLORS["badge_late_bg"], foreground=COLORS["badge_late_fg"])
        tree.tag_configure("status_inativo", foreground=COLORS["text_muted"])
        return tree

    @staticmethod
    def clear_tree(tree: ttk.Treeview) -> None:
        """Remove todas as linhas de um Treeview."""
        for item in tree.get_children():
            tree.delete(item)

    @staticmethod
    def add_labeled_field(
        parent: tk.Widget,
        label_text: str,
        row: int,
        widget_factory: Callable[[tk.Widget], tk.Widget],
        column: int = 0,
        colspan: int = 1,
        padx: tuple[int, int] = (0, 8),
    ) -> Any:
        """Posiciona rótulo acima de campo de entrada em layout grid."""
        wrapper = tk.Frame(parent, bg=COLORS["surface"])
        wrapper.grid(row=row, column=column, columnspan=colspan, sticky="ew", padx=padx, pady=(0, 8))
        tk.Label(
            wrapper,
            text=label_text,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 2))
        widget = widget_factory(wrapper)
        widget.pack(fill="x")
        return widget

    @staticmethod
    def build_search_bar(
        parent: tk.Widget,
        search_var: tk.StringVar,
        on_search: Callable[[], None],
        placeholder_label: str = "Buscar:",
        extra_filters: Optional[Callable[[tk.Frame], None]] = None,
    ) -> tk.Frame:
        """Cria barra de pesquisa padronizada acima das tabelas."""
        bar = tk.Frame(parent, bg=COLORS["surface"])
        bar.pack(fill="x", padx=14, pady=(4, 10))

        tk.Label(
            bar,
            text=placeholder_label,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 6))

        entry = ttk.Entry(bar, textvariable=search_var, width=28)
        entry.pack(side="left", padx=(0, 6))
        entry.bind("<Return>", lambda _e: on_search())

        if extra_filters:
            extra_filters(bar)

        BaseView.make_button(bar, "🔍 Filtrar", on_search, variant="secondary").pack(side="left", padx=(6, 0))
        return bar

    @staticmethod
    def extract_id_prefix(display_text: str) -> Optional[int]:
        """Extrai o ID inteiro do formato '12 - Nome do Item'."""
        if not display_text or " - " not in display_text:
            return None
        prefix = display_text.split(" - ", 1)[0].strip()
        return int(prefix) if prefix.isdigit() else None

    @staticmethod
    def select_combo_by_id(combo: ttk.Combobox, options: Iterable[str], target_id: Optional[int]) -> None:
        """Seleciona item em Combobox cujo prefixo corresponda ao ID desejado."""
        opts = list(options)
        if target_id is None:
            combo.set(opts[0] if opts else "")
            return
        prefix = f"{target_id} - "
        for opt in opts:
            if opt.startswith(prefix):
                combo.set(opt)
                return
        combo.set(opts[0] if opts else "")
