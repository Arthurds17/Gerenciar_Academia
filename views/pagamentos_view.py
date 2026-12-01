"""Tela de gerenciamento (CRUD) de Pagamentos e Mensalidades."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Callable, Optional

from config import COLORS, FORMAS_PAGAMENTO, STATUS_PAGAMENTO
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import (
    Aluno,
    Pagamento,
    Plano,
    Usuario,
    formatar_data_br,
    parse_data_br_ou_iso,
    parse_float_positivo,
)
from views.base import BaseView


class PagamentosView(BaseView):
    """CRUD completo de Mensalidades com baixa rápida e geração em lote."""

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
        self._pagamentos_cache: dict[int, Pagamento] = {}
        self._alunos_map: dict[int, Aluno] = {}
        self._planos_map: dict[int, Plano] = {}
        self._alunos_opts: list[str] = []
        self._planos_opts: list[str] = ["Avulso"]

        self._search_var = tk.StringVar()
        self._status_filter_var = tk.StringVar(value="Todos")
        self._comp_filter_var = tk.StringVar()

        self._aluno_var = tk.StringVar()
        self._plano_var = tk.StringVar(value="Avulso")
        self._comp_var = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self._valor_var = tk.StringVar()
        self._venc_var = tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
        self._pag_var = tk.StringVar()
        self._forma_var = tk.StringVar(value=FORMAS_PAGAMENTO[0])
        self._status_var = tk.StringVar(value="Pendente")
        self._obs_var = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        pane = tk.Frame(self, bg=COLORS["bg"])
        pane.pack(fill="both", expand=True, padx=16, pady=14)
        pane.grid_columnconfigure(0, weight=0, minsize=360)
        pane.grid_columnconfigure(1, weight=1)
        pane.grid_rowconfigure(0, weight=1)

        # Formulário à esquerda
        form_card = self.make_card(pane, "Lançamento / Edição de Mensalidade")
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        form = tk.Frame(form_card, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, padx=14, pady=6)
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        self._aluno_combo = self.add_labeled_field(
            form, "Aluno *", 0,
            lambda p: ttk.Combobox(p, textvariable=self._aluno_var, values=self._alunos_opts, state="readonly"),
            colspan=2, padx=(0, 0),
        )
        self._aluno_combo.bind("<<ComboboxSelected>>", self._on_aluno_changed)

        self._plano_combo = self.add_labeled_field(
            form, "Plano de Referência", 1,
            lambda p: ttk.Combobox(p, textvariable=self._plano_var, values=self._planos_opts, state="readonly"),
            colspan=2, padx=(0, 0),
        )
        self._plano_combo.bind("<<ComboboxSelected>>", self._on_plano_changed)

        self.add_labeled_field(
            form, "Competência (AAAA-MM) *", 2,
            lambda p: ttk.Entry(p, textvariable=self._comp_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Valor (R$) *", 2,
            lambda p: ttk.Entry(p, textvariable=self._valor_var),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Vencimento (DD/MM/AAAA) *", 3,
            lambda p: ttk.Entry(p, textvariable=self._venc_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Data Pagamento", 3,
            lambda p: ttk.Entry(p, textvariable=self._pag_var),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Forma de Pagamento *", 4,
            lambda p: ttk.Combobox(p, textvariable=self._forma_var, values=FORMAS_PAGAMENTO, state="readonly"),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Status *", 4,
            lambda p: ttk.Combobox(p, textvariable=self._status_var, values=STATUS_PAGAMENTO, state="readonly"),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Observações", 5,
            lambda p: ttk.Entry(p, textvariable=self._obs_var),
            colspan=2, padx=(0, 0),
        )

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 4))
        self.make_button(btns, "💾 Salvar Mensalidade", self._save, variant="primary").pack(fill="x", pady=(0, 6))

        sub_btns = tk.Frame(btns, bg=COLORS["surface"])
        sub_btns.pack(fill="x", pady=(0, 6))
        self.make_button(sub_btns, "🧹 Novo / Limpar", self._clear_form, variant="neutral").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        self.make_button(sub_btns, "🗑️ Excluir", self._delete, variant="danger").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

        self.make_button(
            btns,
            "📅 Gerar Mensalidades do Mês Atual (Ativos)",
            self._gerar_lote,
            variant="secondary",
        ).pack(fill="x")

        # Tabela à direita
        list_card = self.make_card(pane, "Controle Financeiro e Mensalidades")
        list_card.grid(row=0, column=1, sticky="nsew")

        def add_extra_filters(bar: tk.Frame) -> None:
            tk.Label(
                bar,
                text="Status:",
                bg=COLORS["surface"],
                fg=COLORS["text_muted"],
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left", padx=(6, 4))
            cb = ttk.Combobox(
                bar,
                textvariable=self._status_filter_var,
                values=("Todos",) + STATUS_PAGAMENTO,
                state="readonly",
                width=10,
            )
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())
            self.make_button(bar, "✅ Dar Baixa (Pago)", self._dar_baixa, variant="primary").pack(
                side="right", padx=(6, 0)
            )

        self.build_search_bar(
            list_card,
            self._search_var,
            self._load_table,
            "Buscar:",
            extra_filters=add_extra_filters,
        )

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"])
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._tree = self.build_treeview(
            table_wrap,
            [
                ("id", "ID", 45, "center"),
                ("aluno", "Aluno", 170, "w"),
                ("plano", "Plano", 130, "w"),
                ("competencia", "Compet.", 75, "center"),
                ("valor", "Valor", 90, "e"),
                ("vencimento", "Vencimento", 95, "center"),
                ("pagamento", "Pago em", 95, "center"),
                ("forma", "Forma", 110, "center"),
                ("status", "Status", 85, "center"),
            ],
        )
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

    def refresh(self) -> None:
        """Atualiza listas de alunos, planos e tabela de mensalidades."""
        try:
            alunos = self.db.list_alunos()
            self._alunos_map = {a.id: a for a in alunos if a.id is not None}
            self._alunos_opts = [f"{a.id} - {a.nome}" for a in alunos]
            self._aluno_combo.configure(values=self._alunos_opts)
            if self._alunos_opts and self._aluno_var.get() not in self._alunos_opts:
                self._aluno_var.set(self._alunos_opts[0])
                self._on_aluno_changed()

            planos = self.db.list_planos()
            self._planos_map = {p.id: p for p in planos if p.id is not None}
            self._planos_opts = ["Avulso"] + [f"{p.id} - {p.nome}" for p in planos]
            self._plano_combo.configure(values=self._planos_opts)

            self._load_table()
        except DatabaseError as exc:
            self.show_error("Erro ao carregar Pagamentos", str(exc), exc)

    def _on_aluno_changed(self, _event: object = None) -> None:
        if self._selected_id is not None:
            return
        aluno_id = self.extract_id_prefix(self._aluno_var.get())
        if aluno_id and aluno_id in self._alunos_map:
            aluno = self._alunos_map[aluno_id]
            self.select_combo_by_id(self._plano_combo, self._planos_opts, aluno.plano_id)
            if aluno.plano_id and aluno.plano_id in self._planos_map:
                self._valor_var.set(f"{self._planos_map[aluno.plano_id].valor_mensal:.2f}")

    def _on_plano_changed(self, _event: object = None) -> None:
        plano_id = self.extract_id_prefix(self._plano_var.get())
        if plano_id and plano_id in self._planos_map:
            self._valor_var.set(f"{self._planos_map[plano_id].valor_mensal:.2f}")

    def _load_table(self) -> None:
        try:
            pagamentos = self.db.list_pagamentos(
                busca=self._search_var.get(),
                status=self._status_filter_var.get(),
                competencia=self._comp_filter_var.get(),
            )
            self._pagamentos_cache = {pg.id: pg for pg in pagamentos if pg.id is not None}
            self.clear_tree(self._tree)
            for pg in pagamentos:
                if pg.status == "Pago":
                    tag = "status_pago"
                elif pg.status == "Atrasado":
                    tag = "status_atrasado"
                else:
                    tag = "status_pendente"
                self._tree.insert(
                    "",
                    "end",
                    iid=str(pg.id),
                    values=(
                        pg.id,
                        pg.aluno_nome,
                        pg.plano_nome,
                        pg.competencia,
                        f"R$ {pg.valor:.2f}",
                        formatar_data_br(pg.data_vencimento),
                        formatar_data_br(pg.data_pagamento) or "-",
                        pg.forma_pagamento,
                        pg.status,
                    ),
                    tags=(tag,),
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar mensalidades", str(exc), exc)

    def _on_select(self, _event: object = None) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        pg_id = int(sel[0])
        match = self._pagamentos_cache.get(pg_id)
        if not match:
            return
        self._selected_id = match.id
        self.select_combo_by_id(self._aluno_combo, self._alunos_opts, match.aluno_id)
        self.select_combo_by_id(self._plano_combo, self._planos_opts, match.plano_id)
        self._comp_var.set(match.competencia)
        self._valor_var.set(f"{match.valor:.2f}")
        self._venc_var.set(formatar_data_br(match.data_vencimento))
        self._pag_var.set(formatar_data_br(match.data_pagamento))
        self._forma_var.set(match.forma_pagamento)
        self._status_var.set(match.status)
        self._obs_var.set(match.observacoes)

    def _clear_form(self) -> None:
        self._selected_id = None
        if self._alunos_opts:
            self._aluno_var.set(self._alunos_opts[0])
        self._comp_var.set(date.today().strftime("%Y-%m"))
        self._venc_var.set(date.today().strftime("%d/%m/%Y"))
        self._pag_var.set("")
        self._forma_var.set(FORMAS_PAGAMENTO[0])
        self._status_var.set("Pendente")
        self._obs_var.set("")
        for item in self._tree.selection():
            self._tree.selection_remove(item)
        self._on_aluno_changed()

    def _save(self) -> None:
        aluno_id = self.extract_id_prefix(self._aluno_var.get())
        if not aluno_id:
            self.show_warning("Validação", "Selecione um aluno cadastrado.")
            return
        comp = self._comp_var.get().strip()
        if len(comp) != 7 or comp[4] != "-":
            self.show_warning("Validação", "Informe a competência no formato AAAA-MM (ex: 2026-11).")
            return
        try:
            valor = parse_float_positivo(self._valor_var.get(), "Valor (R$)")
            venc = parse_data_br_ou_iso(self._venc_var.get(), obrigatorio=True)
            data_pag = parse_data_br_ou_iso(self._pag_var.get(), obrigatorio=False)
            pg = Pagamento(
                id=self._selected_id,
                aluno_id=aluno_id,
                plano_id=self.extract_id_prefix(self._plano_var.get()),
                competencia=comp,
                valor=valor,
                data_vencimento=venc,
                data_pagamento=data_pag,
                forma_pagamento=self._forma_var.get(),
                status=self._status_var.get(),
                observacoes=self._obs_var.get().strip(),
            )
            if self._selected_id is None:
                self.db.create_pagamento(pg)
                self.show_info("Sucesso", "Mensalidade lançada com sucesso!")
            else:
                self.db.update_pagamento(pg)
                self.show_info("Sucesso", "Mensalidade atualizada com sucesso!")
            self._clear_form()
            self._load_table()
            self.notify_change()
        except ValueError as exc:
            self.show_warning("Dados inválidos", str(exc))
        except DatabaseError as exc:
            self.show_error("Erro ao salvar mensalidade", str(exc), exc)

    def _dar_baixa(self) -> None:
        sel = self._tree.selection()
        if not sel:
            self.show_warning("Seleção", "Selecione uma mensalidade na tabela para dar baixa.")
            return
        pg_id = int(sel[0])
        values = self._tree.item(sel[0], "values")
        if values[8] == "Pago":
            self.show_info("Aviso", "Esta mensalidade já consta como Paga.")
            return
        forma = self._forma_var.get() or "PIX"
        try:
            self.db.marcar_pagamento_pago(pg_id, forma_pagamento=forma)
            self._clear_form()
            self._load_table()
            self.notify_change()
            self.show_info("Pagamento Confirmado", f"Mensalidade #{pg_id} marcada como Paga ({forma})!")
        except DatabaseError as exc:
            self.show_error("Erro ao dar baixa", str(exc), exc)

    def _gerar_lote(self) -> None:
        comp = self._comp_var.get().strip() or date.today().strftime("%Y-%m")
        if not self.ask_confirm(
            "Geração em Lote",
            f"Deseja gerar mensalidades pendentes para todos os alunos ATIVOS na competência {comp}?",
        ):
            return
        try:
            qtd = self.db.gerar_mensalidades_mes(comp)
            self._load_table()
            self.notify_change()
            self.show_info(
                "Lote Concluído",
                f"{qtd} nova(s) mensalidade(s) gerada(s) para a competência {comp}.",
            )
        except DatabaseError as exc:
            self.show_error("Erro na geração em lote", str(exc), exc)

    def _delete(self) -> None:
        if self._selected_id is None:
            self.show_warning("Seleção", "Selecione uma mensalidade na tabela para excluir.")
            return
        if not self.ask_confirm("Confirmar Exclusão", f"Deseja excluir a mensalidade #{self._selected_id}?"):
            return
        try:
            self.db.delete_pagamento(self._selected_id)
            self._clear_form()
            self._load_table()
            self.notify_change()
            self.show_info("Excluído", "Mensalidade excluída com sucesso.")
        except DatabaseError as exc:
            self.show_error("Erro ao excluir mensalidade", str(exc), exc)
