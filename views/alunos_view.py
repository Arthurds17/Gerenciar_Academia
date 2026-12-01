"""Tela de gerenciamento (CRUD) de Alunos da Academia."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Callable, Optional

from config import COLORS, OBJETIVOS_ALUNO, STATUS_ALUNO
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import (
    Aluno,
    Usuario,
    formatar_data_br,
    formatar_telefone,
    parse_data_br_ou_iso,
    parse_float_positivo,
    validar_e_formatar_cpf,
    validar_email,
)
from views.base import BaseView


class AlunosView(BaseView):
    """CRUD completo de Alunos com cálculo de IMC e check-in rápido."""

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
        self._alunos_cache: dict[int, Aluno] = {}
        self._planos_opts: list[str] = ["Sem Plano"]
        self._instrutores_opts: list[str] = ["Sem Instrutor"]

        self._search_var = tk.StringVar()
        self._status_filter_var = tk.StringVar(value="Todos")

        self._nome_var = tk.StringVar()
        self._cpf_var = tk.StringVar()
        self._nasc_var = tk.StringVar()
        self._tel_var = tk.StringVar()
        self._email_var = tk.StringVar()
        self._plano_var = tk.StringVar(value="Sem Plano")
        self._instrutor_var = tk.StringVar(value="Sem Instrutor")
        self._matricula_var = tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
        self._status_var = tk.StringVar(value=STATUS_ALUNO[0])
        self._peso_var = tk.StringVar()
        self._altura_var = tk.StringVar()
        self._objetivo_var = tk.StringVar(value=OBJETIVOS_ALUNO[0])
        self._imc_preview_var = tk.StringVar(value="IMC: Não calculado")

        self._peso_var.trace_add("write", lambda *_: self._update_imc_preview())
        self._altura_var.trace_add("write", lambda *_: self._update_imc_preview())
        self._build_ui()

    def _build_ui(self) -> None:
        pane = tk.Frame(self, bg=COLORS["bg"])
        pane.pack(fill="both", expand=True, padx=16, pady=14)
        pane.grid_columnconfigure(0, weight=0, minsize=395)
        pane.grid_columnconfigure(1, weight=1)
        pane.grid_rowconfigure(0, weight=1)

        # Formulário à esquerda
        form_card = self.make_card(pane, "Cadastro / Edição de Aluno")
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        form = tk.Frame(form_card, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, padx=14, pady=4)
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
            form, "Data Nascimento (DD/MM/AAAA)", 1,
            lambda p: ttk.Entry(p, textvariable=self._nasc_var),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Telefone", 2,
            lambda p: ttk.Entry(p, textvariable=self._tel_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "E-mail", 2,
            lambda p: ttk.Entry(p, textvariable=self._email_var),
            column=1, padx=(6, 0),
        )
        self._plano_combo = self.add_labeled_field(
            form, "Plano", 3,
            lambda p: ttk.Combobox(p, textvariable=self._plano_var, values=self._planos_opts, state="readonly"),
            column=0, padx=(0, 6),
        )
        self._instrutor_combo = self.add_labeled_field(
            form, "Instrutor Responsável", 3,
            lambda p: ttk.Combobox(p, textvariable=self._instrutor_var, values=self._instrutores_opts, state="readonly"),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Data Matrícula *", 4,
            lambda p: ttk.Entry(p, textvariable=self._matricula_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Status *", 4,
            lambda p: ttk.Combobox(p, textvariable=self._status_var, values=STATUS_ALUNO, state="readonly"),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Peso (kg)", 5,
            lambda p: ttk.Entry(p, textvariable=self._peso_var),
            column=0, padx=(0, 6),
        )
        self.add_labeled_field(
            form, "Altura (cm)", 5,
            lambda p: ttk.Entry(p, textvariable=self._altura_var),
            column=1, padx=(6, 0),
        )
        self.add_labeled_field(
            form, "Objetivo Principal", 6,
            lambda p: ttk.Combobox(p, textvariable=self._objetivo_var, values=OBJETIVOS_ALUNO, state="readonly"),
            column=0, padx=(0, 6),
        )

        # Preview de IMC
        imc_box = tk.Frame(form, bg=COLORS["bg"], highlightbackground=COLORS["border"], highlightthickness=1)
        imc_box.grid(row=6, column=1, sticky="nsew", padx=(6, 0), pady=(14, 8))
        tk.Label(
            imc_box,
            textvariable=self._imc_preview_var,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("Segoe UI", 9, "bold"),
            wraplength=165,
        ).pack(expand=True, padx=6, pady=4)

        obs_wrap = tk.Frame(form, bg=COLORS["surface"])
        obs_wrap.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        tk.Label(
            obs_wrap,
            text="Observações / Restrições Médicas",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 2))
        self._obs_text = tk.Text(obs_wrap, height=3, font=("Segoe UI", 9), relief="solid", bd=1)
        self._obs_text.pack(fill="x")

        btns = tk.Frame(form, bg=COLORS["surface"])
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(4, 4))
        self.make_button(btns, "💾 Salvar Aluno", self._save, variant="primary").pack(fill="x", pady=(0, 6))

        sub_btns = tk.Frame(btns, bg=COLORS["surface"])
        sub_btns.pack(fill="x")
        self.make_button(sub_btns, "🧹 Novo / Limpar", self._clear_form, variant="neutral").pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        self.make_button(sub_btns, "🗑️ Excluir", self._delete, variant="danger").pack(
            side="left", fill="x", expand=True, padx=(4, 0)
        )

        # Tabela à direita
        list_card = self.make_card(pane, "Alunos Matriculados")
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
                values=("Todos",) + STATUS_ALUNO,
                state="readonly",
                width=11,
            )
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())
            self.make_button(
                bar, "⚡ Check-in Rápido", self._quick_checkin, variant="warning"
            ).pack(side="right", padx=(6, 0))

        self.build_search_bar(
            list_card,
            self._search_var,
            self._load_table,
            "Buscar (Nome/CPF):",
            extra_filters=add_extra_filters,
        )

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"])
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._tree = self.build_treeview(
            table_wrap,
            [
                ("id", "ID", 45, "center"),
                ("nome", "Nome", 180, "w"),
                ("cpf", "CPF", 115, "center"),
                ("plano", "Plano", 135, "w"),
                ("instrutor", "Instrutor", 125, "w"),
                ("objetivo", "Objetivo", 120, "w"),
                ("imc", "IMC", 60, "center"),
                ("status", "Status", 80, "center"),
            ],
        )
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

    def _update_imc_preview(self) -> None:
        try:
            peso_txt = self._peso_var.get().strip().replace(",", ".")
            alt_txt = self._altura_var.get().strip().replace(",", ".")
            if not peso_txt or not alt_txt:
                self._imc_preview_var.set("IMC: Não calculado")
                return
            peso = float(peso_txt)
            alt = float(alt_txt)
            if peso <= 0 or alt <= 0:
                self._imc_preview_var.set("IMC: Valores inválidos")
                return
            aluno_tmp = Aluno(peso_kg=peso, altura_cm=alt)
            self._imc_preview_var.set(f"IMC: {aluno_tmp.imc}\n{aluno_tmp.classificacao_imc}")
        except ValueError:
            self._imc_preview_var.set("IMC: Não calculado")

    def refresh(self) -> None:
        """Recarrega combos de planos/instrutores e a tabela de alunos."""
        try:
            planos = self.db.list_planos(apenas_ativos=True)
            self._planos_opts = ["Sem Plano"] + [f"{p.id} - {p.nome} (R$ {p.valor_mensal:.2f})" for p in planos]
            self._plano_combo.configure(values=self._planos_opts)
            if self._plano_var.get() not in self._planos_opts:
                self._plano_var.set(self._planos_opts[1] if len(self._planos_opts) > 1 else "Sem Plano")

            instrutores = self.db.list_instrutores(apenas_ativos=True)
            self._instrutores_opts = ["Sem Instrutor"] + [f"{i.id} - {i.nome}" for i in instrutores]
            self._instrutor_combo.configure(values=self._instrutores_opts)
            if self._instrutor_var.get() not in self._instrutores_opts:
                self._instrutor_var.set(self._instrutores_opts[0])

            self._load_table()
        except DatabaseError as exc:
            self.show_error("Erro ao carregar Alunos", str(exc), exc)

    def _load_table(self) -> None:
        try:
            alunos = self.db.list_alunos(
                busca=self._search_var.get(),
                status=self._status_filter_var.get(),
            )
            self._alunos_cache = {a.id: a for a in alunos if a.id is not None}
            self.clear_tree(self._tree)
            for idx, a in enumerate(alunos):
                row_tag = "odd" if idx % 2 else "even"
                if a.status == "Ativo":
                    tags = (row_tag,)
                elif a.status == "Suspenso":
                    tags = ("status_pendente",)
                else:
                    tags = (row_tag, "status_inativo")
                self._tree.insert(
                    "",
                    "end",
                    iid=str(a.id),
                    values=(
                        a.id,
                        a.nome,
                        a.cpf,
                        a.plano_nome,
                        a.instrutor_nome,
                        a.objetivo,
                        f"{a.imc:.1f}" if a.imc else "-",
                        a.status,
                    ),
                    tags=tags,
                )
        except DatabaseError as exc:
            self.show_error("Erro ao listar alunos", str(exc), exc)

    def _on_select(self, _event: object = None) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        aluno_id = int(sel[0])
        match = self._alunos_cache.get(aluno_id)
        if not match:
            return
        self._selected_id = match.id
        self._nome_var.set(match.nome)
        self._cpf_var.set(match.cpf)
        self._nasc_var.set(formatar_data_br(match.data_nascimento))
        self._tel_var.set(match.telefone)
        self._email_var.set(match.email)
        self.select_combo_by_id(self._plano_combo, self._planos_opts, match.plano_id)
        self.select_combo_by_id(self._instrutor_combo, self._instrutores_opts, match.instrutor_id)
        self._matricula_var.set(formatar_data_br(match.data_matricula))
        self._status_var.set(match.status)
        self._peso_var.set(str(match.peso_kg) if match.peso_kg is not None else "")
        self._altura_var.set(str(match.altura_cm) if match.altura_cm is not None else "")
        self._objetivo_var.set(match.objetivo)
        self._obs_text.delete("1.0", "end")
        self._obs_text.insert("1.0", match.observacoes)

    def _clear_form(self) -> None:
        self._selected_id = None
        self._nome_var.set("")
        self._cpf_var.set("")
        self._nasc_var.set("")
        self._tel_var.set("")
        self._email_var.set("")
        self._plano_var.set(self._planos_opts[1] if len(self._planos_opts) > 1 else "Sem Plano")
        self._instrutor_var.set("Sem Instrutor")
        self._matricula_var.set(date.today().strftime("%d/%m/%Y"))
        self._status_var.set(STATUS_ALUNO[0])
        self._peso_var.set("")
        self._altura_var.set("")
        self._objetivo_var.set(OBJETIVOS_ALUNO[0])
        self._obs_text.delete("1.0", "end")
        for item in self._tree.selection():
            self._tree.selection_remove(item)

    def _save(self) -> None:
        nome = self._nome_var.get().strip()
        if not nome:
            self.show_warning("Validação", "Informe o nome completo do aluno.")
            return
        try:
            cpf_fmt = validar_e_formatar_cpf(self._cpf_var.get())
            data_nasc = parse_data_br_ou_iso(self._nasc_var.get(), obrigatorio=False)
            data_mat = parse_data_br_ou_iso(self._matricula_var.get(), obrigatorio=True)
            tel_fmt = formatar_telefone(self._tel_var.get())
            email_fmt = validar_email(self._email_var.get())
            peso = (
                parse_float_positivo(self._peso_var.get(), "Peso (kg)")
                if self._peso_var.get().strip()
                else None
            )
            altura = (
                parse_float_positivo(self._altura_var.get(), "Altura (cm)")
                if self._altura_var.get().strip()
                else None
            )
            aluno = Aluno(
                id=self._selected_id,
                nome=nome,
                cpf=cpf_fmt,
                data_nascimento=data_nasc,
                telefone=tel_fmt,
                email=email_fmt,
                plano_id=self.extract_id_prefix(self._plano_var.get()),
                instrutor_id=self.extract_id_prefix(self._instrutor_var.get()),
                data_matricula=data_mat,
                status=self._status_var.get(),
                peso_kg=peso,
                altura_cm=altura,
                objetivo=self._objetivo_var.get(),
                observacoes=self._obs_text.get("1.0", "end").strip(),
            )
            if self._selected_id is None:
                self.db.create_aluno(aluno)
                self.show_info("Sucesso", f"Aluno '{nome}' cadastrado com sucesso!")
            else:
                self.db.update_aluno(aluno)
                self.show_info("Sucesso", f"Aluno '{nome}' atualizado com sucesso!")
            self._clear_form()
            self._load_table()
            self.notify_change()
        except ValueError as exc:
            self.show_warning("Dados inválidos", str(exc))
        except DatabaseError as exc:
            self.show_error("Erro ao salvar aluno", str(exc), exc)

    def _delete(self) -> None:
        if self._selected_id is None:
            self.show_warning("Seleção", "Selecione um aluno na tabela para excluir.")
            return
        if not self.ask_confirm(
            "Confirmar Exclusão",
            f"Excluir o aluno '{self._nome_var.get()}' também removerá suas mensalidades, "
            "fichas de treino e histórico de frequência.\n\nDeseja continuar?",
        ):
            return
        try:
            self.db.delete_aluno(self._selected_id)
            self._clear_form()
            self._load_table()
            self.notify_change()
            self.show_info("Excluído", "Aluno excluído com sucesso.")
        except DatabaseError as exc:
            self.show_error("Erro ao excluir aluno", str(exc), exc)

    def _quick_checkin(self) -> None:
        """Registra presença imediata para o aluno selecionado na lista."""
        sel = self._tree.selection()
        if not sel:
            self.show_warning("Seleção", "Selecione um aluno na tabela para registrar o check-in.")
            return
        aluno_id = int(sel[0])
        values = self._tree.item(sel[0], "values")
        aluno_nome = values[1]
        status = values[7]
        if status != "Ativo":
            if not self.ask_confirm(
                "Aluno não ativo",
                f"O aluno '{aluno_nome}' está com status '{status}'. Registrar check-in mesmo assim?",
            ):
                return
        try:
            self.db.registrar_checkin(aluno_id, "Check-in rápido na recepção")
            self.notify_change()
            self.show_info("Check-in Confirmado", f"Presença registrada para '{aluno_nome}'!")
        except DatabaseError as exc:
            self.show_error("Erro no check-in", str(exc), exc)
