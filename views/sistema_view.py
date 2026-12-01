"""Tela de administração de Usuários do sistema e visualizador do arquivo error.log."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from config import COLORS, PERFIS_USUARIO
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import Usuario
from views.base import BaseView


class SistemaView(BaseView):
    """Gerencia usuários de acesso (CRUD) e inspeciona logs de erro (error.log)."""

    def __init__(
        self,
        parent: tk.Widget,
        db: DatabaseManager,
        logger: Logger,
        current_user: Usuario,
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, db, logger, current_user, on_data_changed)
        self._selected_user_id: Optional[int] = None
        self._users_cache: dict[int, Usuario] = {}
        self._username_var = tk.StringVar()
        self._nome_var = tk.StringVar()
        self._perfil_var = tk.StringVar(value=PERFIS_USUARIO[1])
        self._senha_var = tk.StringVar()
        self._ativo_var = tk.BooleanVar(value=True)
        self._build_ui()

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=16, pady=14)

        tab_logs = tk.Frame(notebook, bg=COLORS["bg"])
        tab_users = tk.Frame(notebook, bg=COLORS["bg"])
        notebook.add(tab_logs, text="  📋 Logs do Sistema (error.log)  ")
        notebook.add(tab_users, text="  🔐 Usuários de Acesso  ")

        self._build_logs_tab(tab_logs)
        self._build_users_tab(tab_users)

    def _build_logs_tab(self, parent: tk.Frame) -> None:
        card = self.make_card(parent, f"Visualizador do Arquivo de Logs ({self.logger.log_path.name})")
        card.pack(fill="both", expand=True, pady=(10, 0))

        toolbar = tk.Frame(card, bg=COLORS["surface"])
        toolbar.pack(fill="x", padx=14, pady=(4, 8))

        tk.Label(
            toolbar,
            text=f"Caminho: {self.logger.log_path}",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 9),
        ).pack(side="left")

        self.make_button(toolbar, "🧹 Limpar Log", self._clear_logs, variant="danger").pack(side="right", padx=(6, 0))
        self.make_button(toolbar, "🧪 Simular Erro de Teste", self._simulate_error, variant="warning").pack(
            side="right", padx=(6, 0)
        )
        self.make_button(toolbar, "🔄 Atualizar Log", self._load_logs, variant="secondary").pack(side="right")

        txt_wrap = tk.Frame(card, bg=COLORS["surface"])
        txt_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self._log_text = tk.Text(
            txt_wrap,
            font=("Consolas", 9),
            bg="#0F172A",
            fg="#E2E8F0",
            insertbackground="#FFFFFF",
            relief="flat",
            wrap="none",
        )
        vsb = ttk.Scrollbar(txt_wrap, orient="vertical", command=self._log_text.yview)
        hsb = ttk.Scrollbar(txt_wrap, orient="horizontal", command=self._log_text.xview)
        self._log_text.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self._log_text.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        txt_wrap.grid_rowconfigure(0, weight=1)
        txt_wrap.grid_columnconfigure(0, weight=1)

    def _build_users_tab(self, parent: tk.Frame) -> None:
        pane = tk.Frame(parent, bg=COLORS["bg"])
        pane.pack(fill="both", expand=True, pady=(10, 0))
        pane.grid_columnconfigure(0, weight=0, minsize=340)
        pane.grid_columnconfigure(1, weight=1)
        pane.grid_rowconfigure(0, weight=1)

        form_card = self.make_card(pane, "Cadastro / Edição de Usuário")
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        form = tk.Frame(form_card, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, padx=14, pady=6)
        form.grid_columnconfigure(0, weight=1)

        if self.current_user.perfil != "admin":
            tk.Label(
                form,
                text="Somente usuários com perfil 'admin' podem gerenciar contas.",
                bg=COLORS["badge_pending_bg"],
                fg=COLORS["badge_pending_fg"],
                font=("Segoe UI", 9, "bold"),
                wraplength=300,
                padx=8,
                pady=6,
            ).grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self.add_labeled_field(
            form, "Login (username) *", 1,
            lambda p: ttk.Entry(p, textvariable=self._username_var),
            padx=(0, 0),
        )
        self.add_labeled_field(
            form, "Nome Completo *", 2,
            lambda p: ttk.Entry(p, textvariable=self._nome_var),
            padx=(0, 0),
        )
        self.add_labeled_field(
            form, "Perfil de Acesso *", 3,
            lambda p: ttk.Combobox(p, textvariable=self._perfil_var, values=PERFIS_USUARIO, state="readonly"),
            padx=(0, 0),
        )
        self.add_labeled_field(
            form, "Senha (obrigatória ao criar; opcional ao editar)", 4,
            lambda p: ttk.Entry(p, textvariable=self._senha_var, show="*"),
            padx=(0, 0),
        )
        ttk.Checkbutton(form, text="Usuário ativo", variable=self._ativo_var).grid(
            row=5, column=0, sticky="w", pady=(2, 12)
        )

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=6, column=0, sticky="ew")
        self.make_button(btns, "💾 Salvar Usuário", self._save_user, variant="primary").pack(fill="x", pady=(0, 6))
        sub = tk.Frame(btns, bg=COLORS["surface"])
        sub.pack(fill="x")
        self.make_button(sub, "🧹 Novo / Limpar", self._clear_user_form, variant="neutral").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        self.make_button(sub, "🗑️ Excluir", self._delete_user, variant="danger").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

        list_card = self.make_card(pane, "Usuários Cadastrados")
        list_card.grid(row=0, column=1, sticky="nsew")
        wrap = tk.Frame(list_card, bg=COLORS["surface"])
        wrap.pack(fill="both", expand=True, padx=14, pady=12)

        self._tree_users = self.build_treeview(
            wrap,
            [
                ("id", "ID", 50, "center"),
                ("username", "Login", 130, "w"),
                ("nome", "Nome Completo", 210, "w"),
                ("perfil", "Perfil", 100, "center"),
                ("ativo", "Status", 80, "center"),
            ],
        )
        self._tree_users.bind("<<TreeviewSelect>>", self._on_select_user)

    def refresh(self) -> None:
        """Atualiza visualizador de logs e tabela de usuários."""
        self._load_logs()
        self._load_users()

    def _load_logs(self) -> None:
        content = self.logger.read_logs(max_lines=300)
        self._log_text.configure(state="normal")
        self._log_text.delete("1.0", "end")
        self._log_text.insert("1.0", content)
        self._log_text.see("end")
        self._log_text.configure(state="disabled")

    def _simulate_error(self) -> None:
        try:
            raise RuntimeError("Erro simulado para verificação de gravação no error.log.")
        except RuntimeError as exc:
            self.logger.log_exception("Teste de registro de erro acionado na interface", exc, context="SistemaView")
        self._load_logs()
        self.show_info(
            "Log Registrado",
            f"Um erro de teste com stack trace foi gravado em:\n{self.logger.log_path}",
        )

    def _clear_logs(self) -> None:
        if not self.ask_confirm("Limpar Logs", "Deseja limpar o conteúdo atual de error.log?"):
            return
        self.logger.clear_logs()
        self._load_logs()

    def _load_users(self) -> None:
        try:
            users = self.db.list_usuarios()
            self._users_cache = {u.id: u for u in users if u.id is not None}
            self.clear_tree(self._tree_users)
            for idx, u in enumerate(users):
                tag = "odd" if idx % 2 else "even"
                tags = (tag,) if u.ativo else (tag, "status_inativo")
                self._tree_users.insert(
                    "",
                    "end",
                    iid=str(u.id),
                    values=(u.id, u.username, u.nome_completo, u.perfil, "Ativo" if u.ativo else "Inativo"),
                    tags=tags,
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar usuários", str(exc), exc)

    def _on_select_user(self, _event: object = None) -> None:
        sel = self._tree_users.selection()
        if not sel:
            return
        uid = int(sel[0])
        match = self._users_cache.get(uid)
        if not match:
            return
        self._selected_user_id = match.id
        self._username_var.set(match.username)
        self._nome_var.set(match.nome_completo)
        self._perfil_var.set(match.perfil)
        self._ativo_var.set(match.ativo)
        self._senha_var.set("")

    def _clear_user_form(self) -> None:
        self._selected_user_id = None
        self._username_var.set("")
        self._nome_var.set("")
        self._perfil_var.set(PERFIS_USUARIO[1])
        self._senha_var.set("")
        self._ativo_var.set(True)
        for item in self._tree_users.selection():
            self._tree_users.selection_remove(item)

    def _require_admin(self) -> bool:
        if self.current_user.perfil != "admin":
            self.show_warning("Acesso Restrito", "Apenas administradores podem criar, editar ou excluir usuários.")
            return False
        return True

    def _save_user(self) -> None:
        if not self._require_admin():
            return
        username = self._username_var.get().strip()
        nome = self._nome_var.get().strip()
        senha = self._senha_var.get()
        if not username or not nome:
            self.show_warning("Validação", "Informe o login e o nome completo.")
            return
        if self._selected_user_id is None and len(senha) < 4:
            self.show_warning("Validação", "Informe uma senha com pelo menos 4 caracteres para o novo usuário.")
            return
        try:
            usuario = Usuario(
                id=self._selected_user_id,
                username=username,
                nome_completo=nome,
                perfil=self._perfil_var.get(),
                ativo=self._ativo_var.get(),
            )
            if self._selected_user_id is None:
                self.db.create_usuario(usuario, senha)
                self.show_info("Sucesso", f"Usuário '{username}' criado com sucesso!")
            else:
                self.db.update_usuario(usuario, new_password=senha)
                self.show_info("Sucesso", f"Usuário '{username}' atualizado com sucesso!")
            self._clear_user_form()
            self._load_users()
        except DatabaseError as exc:
            self.show_error("Erro ao salvar usuário", str(exc), exc)

    def _delete_user(self) -> None:
        if not self._require_admin():
            return
        if self._selected_user_id is None:
            self.show_warning("Seleção", "Selecione um usuário na tabela para excluir.")
            return
        if self._selected_user_id == self.current_user.id:
            self.show_warning("Ação Inválida", "Você não pode excluir o usuário que está logado atualmente.")
            return
        if not self.ask_confirm("Confirmar Exclusão", f"Deseja excluir o usuário '{self._username_var.get()}'?"):
            return
        try:
            self.db.delete_usuario(self._selected_user_id)
            self._clear_user_form()
            self._load_users()
            self.show_info("Excluído", "Usuário excluído com sucesso.")
        except DatabaseError as exc:
            self.show_error("Erro ao excluir usuário", str(exc), exc)
