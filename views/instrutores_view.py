"""Tela de gerenciamento (CRUD) de Instrutores da Academia."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from config import COLORS, ESPECIALIDADES_INSTRUTOR, TURNOS_INSTRUTOR
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import (
    Instrutor,
    Usuario,
    formatar_telefone,
    validar_e_formatar_cpf,
    validar_email,
)
from views.base import BaseView


class InstrutoresView(BaseView):
    """CRUD completo de Instrutores e Professores."""

    def __init__(
        self,
        parent: tk.Widget,
        db: DatabaseManager,
        logger: Logger,
        current_user: Usuario,
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, db, logger, current_user, on_data_changed)
        self._selected_id: Optional[int] = None
        self._instrutores_cache: dict[int, Instrutor] = {}
        self._search_var = tk.StringVar()
        self._nome_var = tk.StringVar()
        self._cpf_var = tk.StringVar()
        self._esp_var = tk.StringVar(value=ESPECIALIDADES_INSTRUTOR[0])
        self._cref_var = tk.StringVar()
        self._tel_var = tk.StringVar()
        self._email_var = tk.StringVar()
        self._turno_var = tk.StringVar(value=TURNOS_INSTRUTOR[-1])
        self._ativo_var = tk.BooleanVar(value=True)
        self._build_ui()

    def _build_ui(self) -> None:
        pane = tk.Frame(self, bg=COLORS["bg"])
        pane.pack(fill="both", expand=True, padx=16, pady=14)
        pane.grid_columnconfigure(0, weight=0, minsize=360)
        pane.grid_columnconfigure(1, weight=1)
        pane.grid_rowconfigure(0, weight=1)

        # Formulário à esquerda
        form_card = self.make_card(pane, "Cadastro / Edição de Instrutor")
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        form = tk.Frame(form_card, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, padx=14, pady=6)
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        self.add_labeled_field(
            form, "Nome Completo *", 0,
            lambda p: ttk.Entry(p, textvariable=self._nome_var),
            colspan=2, padx=(0, 0),
        )
        self.add_labeled_field(
            form, "CPF (11 dígitos) *", 1,
            lambda p: ttk.Entry(p, textvariable=self._cpf_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "CREF", 1,
            lambda p: ttk.Entry(p, textvariable=self._cref_var),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Especialidade *", 2,
            lambda p: ttk.Combobox(p, textvariable=self._esp_var, values=ESPECIALIDADES_INSTRUTOR, state="readonly"),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Turno *", 2,
            lambda p: ttk.Combobox(p, textvariable=self._turno_var, values=TURNOS_INSTRUTOR, state="readonly"),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Telefone", 3,
            lambda p: ttk.Entry(p, textvariable=self._tel_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "E-mail", 3,
            lambda p: ttk.Entry(p, textvariable=self._email_var),
            column=1, padx=(6, 0),
        )

        ttk.Checkbutton(
            form,
            text="Instrutor ativo no quadro de horários",
            variable=self._ativo_var,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(2, 12))

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(6, 4))
        self.make_button(btns, "💾 Salvar Instrutor", self._save, variant="primary").pack(fill="x", pady=(0, 6))

        sub_btns = tk.Frame(btns, bg=COLORS["surface"])
        sub_btns.pack(fill="x")
        self.make_button(sub_btns, "🧹 Novo / Limpar", self._clear_form, variant="neutral").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        self.make_button(sub_btns, "🗑️ Excluir", self._delete, variant="danger").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

        # Tabela à direita
        list_card = self.make_card(pane, "Equipe de Instrutores")
        list_card.grid(row=0, column=1, sticky="nsew")

        self.build_search_bar(list_card, self._search_var, self.refresh, "Buscar instrutor:")

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"])
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._tree = self.build_treeview(
            table_wrap,
            [
                ("id", "ID", 45, "center"),
                ("nome", "Nome", 170, "w"),
                ("cpf", "CPF", 115, "center"),
                ("especialidade", "Especialidade", 145, "w"),
                ("cref", "CREF", 115, "w"),
                ("turno", "Turno", 80, "center"),
                ("telefone", "Telefone", 115, "center"),
                ("ativo", "Status", 75, "center"),
            ],
        )
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

    def refresh(self) -> None:
        """Recarrega a lista de instrutores."""
        try:
            instrutores = self.db.list_instrutores(busca=self._search_var.get())
            self._instrutores_cache = {i.id: i for i in instrutores if i.id is not None}
            self.clear_tree(self._tree)
            for idx, inst in enumerate(instrutores):
                tag = "odd" if idx % 2 else "even"
                tags = (tag,) if inst.ativo else (tag, "status_inativo")
                self._tree.insert(
                    "",
                    "end",
                    iid=str(inst.id),
                    values=(
                        inst.id,
                        inst.nome,
                        inst.cpf,
                        inst.especialidade,
                        inst.cref,
                        inst.turno,
                        inst.telefone,
                        "Ativo" if inst.ativo else "Inativo",
                    ),
                    tags=tags,
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar instrutores", str(exc), exc)

    def _on_select(self, _event: object = None) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        inst_id = int(sel[0])
        match = self._instrutores_cache.get(inst_id)
        if not match:
            return
        self._selected_id = match.id
        self._nome_var.set(match.nome)
        self._cpf_var.set(match.cpf)
        self._esp_var.set(match.especialidade)
        self._cref_var.set(match.cref)
        self._tel_var.set(match.telefone)
        self._email_var.set(match.email)
        self._turno_var.set(match.turno)
        self._ativo_var.set(match.ativo)

    def _clear_form(self) -> None:
        self._selected_id = None
        self._nome_var.set("")
        self._cpf_var.set("")
        self._esp_var.set(ESPECIALIDADES_INSTRUTOR[0])
        self._cref_var.set("")
        self._tel_var.set("")
        self._email_var.set("")
        self._turno_var.set(TURNOS_INSTRUTOR[-1])
        self._ativo_var.set(True)
        for item in self._tree.selection():
            self._tree.selection_remove(item)

    def _save(self) -> None:
        nome = self._nome_var.get().strip()
        if not nome:
            self.show_warning("Validação", "Informe o nome do instrutor.")
            return
        try:
            cpf_fmt = validar_e_formatar_cpf(self._cpf_var.get())
            email_fmt = validar_email(self._email_var.get())
            tel_fmt = formatar_telefone(self._tel_var.get())
            inst = Instrutor(
                id=self._selected_id,
                nome=nome,
                cpf=cpf_fmt,
                especialidade=self._esp_var.get(),
                cref=self._cref_var.get().strip(),
                telefone=tel_fmt,
                email=email_fmt,
                turno=self._turno_var.get(),
                ativo=self._ativo_var.get(),
            )
            if self._selected_id is None:
                self.db.create_instrutor(inst)
                self.show_info("Sucesso", f"Instrutor '{nome}' cadastrado com sucesso!")
            else:
                self.db.update_instrutor(inst)
                self.show_info("Sucesso", f"Instrutor '{nome}' atualizado com sucesso!")
            self._clear_form()
            self.refresh()
            self.notify_change()
        except ValueError as exc:
            self.show_warning("Dados inválidos", str(exc))
        except DatabaseError as exc:
            self.show_error("Erro ao salvar instrutor", str(exc), exc)

    def _delete(self) -> None:
        if self._selected_id is None:
            self.show_warning("Seleção", "Selecione um instrutor na tabela para excluir.")
            return
        if not self.ask_confirm(
            "Confirmar Exclusão",
            f"Deseja realmente excluir o instrutor '{self._nome_var.get()}'?",
        ):
            return
        try:
            self.db.delete_instrutor(self._selected_id)
            self._clear_form()
            self.refresh()
            self.notify_change()
            self.show_info("Excluído", "Instrutor excluído com sucesso.")
        except DatabaseError as exc:
            self.show_error("Erro ao excluir instrutor", str(exc), exc)
