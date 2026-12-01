"""Tela de gerenciamento de Fichas de Treino (CRUD) e Controle de Frequência."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from config import COLORS, DIVISOES_TREINO, OBJETIVOS_ALUNO
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import Treino, Usuario
from views.base import BaseView


class TreinosView(BaseView):
    """Gerencia fichas de treino dos alunos e registros de check-in."""

    def __init__(
        self,
        parent: tk.Widget,
        db: DatabaseManager,
        logger: Logger,
        current_user: Usuario,
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, db, logger, current_user, on_data_changed)
        self._selected_treino_id: Optional[int] = None
        self._treinos_cache: dict[int, Treino] = {}
        self._alunos_opts: list[str] = []
        self._instrutores_opts: list[str] = ["Sem Instrutor"]

        # Variáveis de Treinos
        self._search_treino_var = tk.StringVar()
        self._aluno_var = tk.StringVar()
        self._instrutor_var = tk.StringVar(value="Sem Instrutor")
        self._ficha_var = tk.StringVar()
        self._objetivo_var = tk.StringVar(value=OBJETIVOS_ALUNO[0])
        self._divisao_var = tk.StringVar(value=DIVISOES_TREINO[2])
        self._dias_var = tk.StringVar(value="Seg / Qua / Sex")
        self._ativo_var = tk.BooleanVar(value=True)

        # Variáveis de Frequência
        self._search_freq_var = tk.StringVar()
        self._freq_aluno_var = tk.StringVar()
        self._freq_obs_var = tk.StringVar(value="Treino regular")

        self._build_ui()

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=16, pady=14)

        tab_treinos = tk.Frame(notebook, bg=COLORS["bg"])
        tab_freq = tk.Frame(notebook, bg=COLORS["bg"])
        notebook.add(tab_treinos, text="  🏋️ Fichas de Treino  ")
        notebook.add(tab_freq, text="  ⏱️ Frequência / Check-in  ")

        self._build_treinos_tab(tab_treinos)
        self._build_frequencia_tab(tab_freq)

    def _build_treinos_tab(self, parent: tk.Frame) -> None:
        pane = tk.Frame(parent, bg=COLORS["bg"])
        pane.pack(fill="both", expand=True, pady=(10, 0))
        pane.grid_columnconfigure(0, weight=0, minsize=380)
        pane.grid_columnconfigure(1, weight=1)
        pane.grid_rowconfigure(0, weight=1)

        form_card = self.make_card(pane, "Prescrição / Edição de Ficha")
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
        self._instrutor_combo = self.add_labeled_field(
            form, "Instrutor Responsável", 1,
            lambda p: ttk.Combobox(p, textvariable=self._instrutor_var, values=self._instrutores_opts, state="readonly"),
            colspan=2, padx=(0, 0),
        )
        self.add_labeled_field(
            form, "Nome da Ficha *", 2,
            lambda p: ttk.Entry(p, textvariable=self._ficha_var),
            colspan=2, padx=(0, 0),
        )
        self.add_labeled_field(
            form, "Objetivo", 3,
            lambda p: ttk.Combobox(p, textvariable=self._objetivo_var, values=OBJETIVOS_ALUNO, state="readonly"),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Divisão", 3,
            lambda p: ttk.Combobox(p, textvariable=self._divisao_var, values=DIVISOES_TREINO, state="readonly"),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Dias da Semana", 4,
            lambda p: ttk.Entry(p, textvariable=self._dias_var),
            colspan=2, padx=(0, 0),
        )

        ex_wrap = tk.Frame(form, bg=COLORS["surface"])
        ex_wrap.grid(row=5, column=0, columnspan=2, sticky="nsew", pady=(0, 6))
        form.grid_rowconfigure(5, weight=1)
        tk.Label(
            ex_wrap,
            text="Exercícios, Séries e Repetições *",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 2))
        self._exercicios_text = tk.Text(ex_wrap, height=6, font=("Segoe UI", 9), relief="solid", bd=1)
        self._exercicios_text.pack(fill="both", expand=True)

        ttk.Checkbutton(form, text="Ficha ativa no momento", variable=self._ativo_var).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(2, 8)
        )

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(2, 4))
        self.make_button(btns, "💾 Salvar Ficha", self._save_treino, variant="primary").pack(fill="x", pady=(0, 6))

        sub_btns = tk.Frame(btns, bg=COLORS["surface"])
        sub_btns.pack(fill="x")
        self.make_button(sub_btns, "🧹 Novo / Limpar", self._clear_treino_form, variant="neutral").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        self.make_button(sub_btns, "🗑️ Excluir", self._delete_treino, variant="danger").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

        # Lista à direita
        list_card = self.make_card(pane, "Fichas de Treino Cadastradas")
        list_card.grid(row=0, column=1, sticky="nsew")

        self.build_search_bar(list_card, self._search_treino_var, self._load_treinos, "Buscar ficha/aluno:")

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"])
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._tree_treinos = self.build_treeview(
            table_wrap,
            [
                ("id", "ID", 45, "center"),
                ("aluno", "Aluno", 165, "w"),
                ("ficha", "Nome da Ficha", 165, "w"),
                ("divisao", "Divisão", 85, "center"),
                ("objetivo", "Objetivo", 120, "w"),
                ("dias", "Dias", 120, "w"),
                ("instrutor", "Instrutor", 125, "w"),
                ("ativo", "Status", 70, "center"),
            ],
        )
        self._tree_treinos.bind("<<TreeviewSelect>>", self._on_select_treino)

    def _build_frequencia_tab(self, parent: tk.Frame) -> None:
        container = tk.Frame(parent, bg=COLORS["bg"])
        container.pack(fill="both", expand=True, pady=(10, 0))

        top_card = self.make_card(container, "Registrar Check-in de Presença")
        top_card.pack(fill="x", pady=(0, 12))

        row = tk.Frame(top_card, bg=COLORS["surface"])
        row.pack(fill="x", padx=14, pady=(4, 12))

        tk.Label(
            row, text="Aluno:", bg=COLORS["surface"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=(0, 6))
        self._freq_aluno_combo = ttk.Combobox(
            row, textvariable=self._freq_aluno_var, values=self._alunos_opts, state="readonly", width=32
        )
        self._freq_aluno_combo.pack(side="left", padx=(0, 12))

        tk.Label(
            row, text="Observação:", bg=COLORS["surface"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=(0, 6))
        ttk.Entry(row, textvariable=self._freq_obs_var, width=32).pack(side="left", padx=(0, 12))

        self.make_button(row, "✅ Registrar Check-in Agora", self._registrar_checkin, variant="primary").pack(
            side="left"
        )

        list_card = self.make_card(container, "Histórico Recente de Check-ins")
        list_card.pack(fill="both", expand=True)

        def extra(bar: tk.Frame) -> None:
            self.make_button(bar, "🗑️ Excluir Registro", self._delete_frequencia, variant="danger").pack(side="right")

        self.build_search_bar(
            list_card,
            self._search_freq_var,
            self._load_frequencia,
            "Buscar por aluno:",
            extra_filters=extra,
        )

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"])
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._tree_freq = self.build_treeview(
            table_wrap,
            [
                ("id", "ID", 60, "center"),
                ("aluno", "Aluno", 240, "w"),
                ("data_hora", "Data e Hora", 170, "center"),
                ("obs", "Observação", 360, "w"),
            ],
        )

    def refresh(self) -> None:
        """Recarrega alunos, instrutores, fichas de treino e histórico de check-ins."""
        try:
            alunos = self.db.list_alunos()
            self._alunos_opts = [f"{a.id} - {a.nome}" for a in alunos]
            self._aluno_combo.configure(values=self._alunos_opts)
            self._freq_aluno_combo.configure(values=self._alunos_opts)
            if self._alunos_opts:
                if self._aluno_var.get() not in self._alunos_opts:
                    self._aluno_var.set(self._alunos_opts[0])
                if self._freq_aluno_var.get() not in self._alunos_opts:
                    self._freq_aluno_var.set(self._alunos_opts[0])

            instrutores = self.db.list_instrutores(apenas_ativos=True)
            self._instrutores_opts = ["Sem Instrutor"] + [f"{i.id} - {i.nome}" for i in instrutores]
            self._instrutor_combo.configure(values=self._instrutores_opts)
            if self._instrutor_var.get() not in self._instrutores_opts:
                self._instrutor_var.set(self._instrutores_opts[0])

            self._load_treinos()
            self._load_frequencia()
        except DatabaseError as exc:
            self.show_error("Erro ao carregar Treinos/Frequência", str(exc), exc)

    def _load_treinos(self) -> None:
        try:
            treinos = self.db.list_treinos(busca=self._search_treino_var.get())
            self._treinos_cache = {t.id: t for t in treinos if t.id is not None}
            self.clear_tree(self._tree_treinos)
            for idx, t in enumerate(treinos):
                tag = "odd" if idx % 2 else "even"
                tags = (tag,) if t.ativo else (tag, "status_inativo")
                self._tree_treinos.insert(
                    "",
                    "end",
                    iid=str(t.id),
                    values=(
                        t.id,
                        t.aluno_nome,
                        t.nome_ficha,
                        t.divisao,
                        t.objetivo,
                        t.dias_semana,
                        t.instrutor_nome,
                        "Ativo" if t.ativo else "Inativo",
                    ),
                    tags=tags,
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar treinos", str(exc), exc)

    def _load_frequencia(self) -> None:
        try:
            registros = self.db.list_frequencia(busca=self._search_freq_var.get())
            self.clear_tree(self._tree_freq)
            for idx, f in enumerate(registros):
                tag = "odd" if idx % 2 else "even"
                dt_str = f.data_hora.strftime("%d/%m/%Y %H:%M") if f.data_hora else ""
                self._tree_freq.insert(
                    "",
                    "end",
                    iid=str(f.id),
                    values=(f.id, f.aluno_nome, dt_str, f.observacao),
                    tags=(tag,),
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar frequência", str(exc), exc)

    def _on_select_treino(self, _event: object = None) -> None:
        sel = self._tree_treinos.selection()
        if not sel:
            return
        treino_id = int(sel[0])
        match = self._treinos_cache.get(treino_id)
        if not match:
            return
        self._selected_treino_id = match.id
        self.select_combo_by_id(self._aluno_combo, self._alunos_opts, match.aluno_id)
        self.select_combo_by_id(self._instrutor_combo, self._instrutores_opts, match.instrutor_id)
        self._ficha_var.set(match.nome_ficha)
        self._objetivo_var.set(match.objetivo)
        self._divisao_var.set(match.divisao)
        self._dias_var.set(match.dias_semana)
        self._ativo_var.set(match.ativo)
        self._exercicios_text.delete("1.0", "end")
        self._exercicios_text.insert("1.0", match.exercicios)

    def _clear_treino_form(self) -> None:
        self._selected_treino_id = None
        if self._alunos_opts:
            self._aluno_var.set(self._alunos_opts[0])
        self._instrutor_var.set("Sem Instrutor")
        self._ficha_var.set("")
        self._objetivo_var.set(OBJETIVOS_ALUNO[0])
        self._divisao_var.set(DIVISOES_TREINO[2])
        self._dias_var.set("Seg / Qua / Sex")
        self._ativo_var.set(True)
        self._exercicios_text.delete("1.0", "end")
        for item in self._tree_treinos.selection():
            self._tree_treinos.selection_remove(item)

    def _save_treino(self) -> None:
        aluno_id = self.extract_id_prefix(self._aluno_var.get())
        if not aluno_id:
            self.show_warning("Validação", "Selecione um aluno.")
            return
        nome_ficha = self._ficha_var.get().strip()
        exercicios = self._exercicios_text.get("1.0", "end").strip()
        if not nome_ficha or not exercicios:
            self.show_warning("Validação", "Informe o nome da ficha e os exercícios.")
            return
        try:
            treino = Treino(
                id=self._selected_treino_id,
                aluno_id=aluno_id,
                instrutor_id=self.extract_id_prefix(self._instrutor_var.get()),
                nome_ficha=nome_ficha,
                objetivo=self._objetivo_var.get(),
                divisao=self._divisao_var.get(),
                dias_semana=self._dias_var.get().strip(),
                exercicios=exercicios,
                ativo=self._ativo_var.get(),
            )
            if self._selected_treino_id is None:
                self.db.create_treino(treino)
                self.show_info("Sucesso", f"Ficha '{nome_ficha}' criada com sucesso!")
            else:
                self.db.update_treino(treino)
                self.show_info("Sucesso", f"Ficha '{nome_ficha}' atualizada com sucesso!")
            self._clear_treino_form()
            self._load_treinos()
            self.notify_change()
        except DatabaseError as exc:
            self.show_error("Erro ao salvar ficha", str(exc), exc)

    def _delete_treino(self) -> None:
        if self._selected_treino_id is None:
            self.show_warning("Seleção", "Selecione uma ficha na tabela para excluir.")
            return
        if not self.ask_confirm("Confirmar Exclusão", f"Deseja excluir a ficha '{self._ficha_var.get()}'?"):
            return
        try:
            self.db.delete_treino(self._selected_treino_id)
            self._clear_treino_form()
            self._load_treinos()
            self.notify_change()
            self.show_info("Excluído", "Ficha de treino excluída.")
        except DatabaseError as exc:
            self.show_error("Erro ao excluir ficha", str(exc), exc)

    def _registrar_checkin(self) -> None:
        aluno_id = self.extract_id_prefix(self._freq_aluno_var.get())
        if not aluno_id:
            self.show_warning("Validação", "Selecione um aluno para o check-in.")
            return
        try:
            self.db.registrar_checkin(aluno_id, self._freq_obs_var.get().strip())
            self._load_frequencia()
            self.notify_change()
            self.show_info("Check-in", "Presença registrada com sucesso!")
        except DatabaseError as exc:
            self.show_error("Erro ao registrar check-in", str(exc), exc)

    def _delete_frequencia(self) -> None:
        sel = self._tree_freq.selection()
        if not sel:
            self.show_warning("Seleção", "Selecione um registro de check-in na tabela para excluir.")
            return
        freq_id = int(sel[0])
        if not self.ask_confirm("Confirmar Exclusão", f"Deseja excluir o registro de check-in #{freq_id}?"):
            return
        try:
            self.db.delete_frequencia(freq_id)
            self._load_frequencia()
            self.notify_change()
        except DatabaseError as exc:
            self.show_error("Erro ao excluir check-in", str(exc), exc)
