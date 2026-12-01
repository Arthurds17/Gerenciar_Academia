"""Tela de gerenciamento (CRUD) dos Planos da Academia."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from config import COLORS
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import Plano, Usuario, parse_float_positivo
from views.base import BaseView


class PlanosView(BaseView):
    """CRUD completo de Planos de Assinatura."""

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
        self._planos_cache: dict[int, Plano] = {}
        self._search_var = tk.StringVar()
        self._nome_var = tk.StringVar()
        self._duracao_var = tk.StringVar(value="30")
        self._valor_var = tk.StringVar()
        self._desc_var = tk.StringVar()
        self._ativo_var = tk.BooleanVar(value=True)
        self._build_ui()

    def _build_ui(self) -> None:
        pane = tk.Frame(self, bg=COLORS["bg"])
        pane.pack(fill="both", expand=True, padx=16, pady=14)
        pane.grid_columnconfigure(0, weight=0, minsize=340)
        pane.grid_columnconfigure(1, weight=1)
        pane.grid_rowconfigure(0, weight=1)

        # Formulário à esquerda
        form_card = self.make_card(pane, "Cadastro / Edição de Plano")
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        form = tk.Frame(form_card, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, padx=14, pady=6)
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        self.add_labeled_field(
            form, "Nome do Plano *", 0,
            lambda p: ttk.Entry(p, textvariable=self._nome_var),
            colspan=2, padx=(0, 0),
        )
        self.add_labeled_field(
            form, "Duração (dias) *", 1,
            lambda p: ttk.Entry(p, textvariable=self._duracao_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Valor Mensal (R$) *", 1,
            lambda p: ttk.Entry(p, textvariable=self._valor_var),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Descrição / Benefícios", 2,
            lambda p: ttk.Entry(p, textvariable=self._desc_var),
            colspan=2, padx=(0, 0),
        )

        ttk.Checkbutton(
            form,
            text="Plano ativo para novas matrículas",
            variable=self._ativo_var,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 12))

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(6, 4))
        self.make_button(btns, "💾 Salvar Plano", self._save, variant="primary").pack(fill="x", pady=(0, 6))

        sub_btns = tk.Frame(btns, bg=COLORS["surface"])
        sub_btns.pack(fill="x")
        self.make_button(sub_btns, "🧹 Novo / Limpar", self._clear_form, variant="neutral").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        self.make_button(sub_btns, "🗑️ Excluir", self._delete, variant="danger").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

        # Tabela à direita
        list_card = self.make_card(pane, "Planos Cadastrados")
        list_card.grid(row=0, column=1, sticky="nsew")

        self.build_search_bar(list_card, self._search_var, self.refresh, "Buscar plano:")

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"])
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._tree = self.build_treeview(
            table_wrap,
            [
                ("id", "ID", 50, "center"),
                ("nome", "Nome", 180, "w"),
                ("duracao", "Duração", 90, "center"),
                ("valor", "Valor Mensal", 110, "e"),
                ("ativo", "Status", 80, "center"),
                ("descricao", "Descrição", 260, "w"),
            ],
        )
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

    def refresh(self) -> None:
        """Recarrega a lista de planos no Treeview."""
        try:
            planos = self.db.list_planos(busca=self._search_var.get())
            self._planos_cache = {p.id: p for p in planos if p.id is not None}
            self.clear_tree(self._tree)
            for idx, p in enumerate(planos):
                tag = "odd" if idx % 2 else "even"
                tags = (tag,) if p.ativo else (tag, "status_inativo")
                self._tree.insert(
                    "",
                    "end",
                    iid=str(p.id),
                    values=(
                        p.id,
                        p.nome,
                        f"{p.duracao_dias} dias",
                        f"R$ {p.valor_mensal:.2f}",
                        "Ativo" if p.ativo else "Inativo",
                        p.descricao,
                    ),
                    tags=tags,
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar planos", str(exc), exc)

    def _on_select(self, _event: object = None) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        plano_id = int(sel[0])
        match = self._planos_cache.get(plano_id)
        if not match:
            return
        self._selected_id = match.id
        self._nome_var.set(match.nome)
        self._duracao_var.set(str(match.duracao_dias))
        self._valor_var.set(f"{match.valor_mensal:.2f}")
        self._desc_var.set(match.descricao)
        self._ativo_var.set(match.ativo)

    def _clear_form(self) -> None:
        self._selected_id = None
        self._nome_var.set("")
        self._duracao_var.set("30")
        self._valor_var.set("")
        self._desc_var.set("")
        self._ativo_var.set(True)
        for item in self._tree.selection():
            self._tree.selection_remove(item)

    def _save(self) -> None:
        nome = self._nome_var.get().strip()
        if not nome:
            self.show_warning("Validação", "Informe o nome do plano.")
            return
        try:
            duracao_txt = self._duracao_var.get().strip()
            if not duracao_txt.isdigit() or int(duracao_txt) <= 0:
                raise ValueError("A duração em dias deve ser um número inteiro positivo.")
            valor = parse_float_positivo(self._valor_var.get(), "Valor Mensal")
            plano = Plano(
                id=self._selected_id,
                nome=nome,
                duracao_dias=int(duracao_txt),
                valor_mensal=valor,
                descricao=self._desc_var.get().strip(),
                ativo=self._ativo_var.get(),
            )
            if self._selected_id is None:
                self.db.create_plano(plano)
                self.show_info("Sucesso", f"Plano '{nome}' cadastrado com sucesso!")
            else:
                self.db.update_plano(plano)
                self.show_info("Sucesso", f"Plano '{nome}' atualizado com sucesso!")
            self._clear_form()
            self.refresh()
            self.notify_change()
        except ValueError as exc:
            self.show_warning("Dados inválidos", str(exc))
        except DatabaseError as exc:
            self.show_error("Erro ao salvar plano", str(exc), exc)

    def _delete(self) -> None:
        if self._selected_id is None:
            self.show_warning("Seleção", "Selecione um plano na tabela para excluir.")
            return
        try:
            vinculados = self.db.count_alunos_no_plano(self._selected_id)
            aviso_extra = (
                f"\n\nAtenção: {vinculados} aluno(s) atualmente usam este plano e ficarão 'Sem Plano'."
                if vinculados > 0
                else ""
            )
            if not self.ask_confirm(
                "Confirmar Exclusão",
                f"Deseja realmente excluir o plano '{self._nome_var.get()}'?{aviso_extra}",
            ):
                return
            self.db.delete_plano(self._selected_id)
            self._clear_form()
            self.refresh()
            self.notify_change()
            self.show_info("Excluído", "Plano excluído com sucesso.")
        except DatabaseError as exc:
            self.show_error("Erro ao excluir plano", str(exc), exc)
