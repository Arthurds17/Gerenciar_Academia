"""Tela de Dashboard com KPIs, gráficos Matplotlib e exportação de relatórios."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, ttk
from typing import Any, Callable, Optional

try:
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError:  # pragma: no cover
    FigureCanvasTkAgg = None  # type: ignore[assignment]

from charts import ChartManager
from config import COLORS
from database import DatabaseError, DatabaseManager
from logger import Logger
from models import Usuario
from reports import ReportGenerator
from views.base import BaseView


class DashboardView(BaseView):
    """Visão geral com indicadores em tempo real e gráficos gerenciais."""

    CHART_MODES = [
        ("Visão Geral (4 Gráficos)", "overview"),
        ("Receita Mensal (Barras)", "receita"),
        ("Alunos por Plano (Rosca)", "planos"),
        ("Frequência Semanal", "frequencia"),
        ("Objetivos dos Alunos", "objetivos"),
    ]

    def __init__(
        self,
        parent: tk.Widget,
        db: DatabaseManager,
        logger: Logger,
        current_user: Usuario,
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, db, logger, current_user, on_data_changed)
        self.chart_manager = ChartManager()
        self.report_generator = ReportGenerator()
        self._current_fig: Any = None
        self._canvas: Any = None
        self._chart_mode_var = tk.StringVar(value=self.CHART_MODES[0][0])
        self._kpi_labels: dict[str, tk.Label] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        # 1. Faixa de KPIs no topo
        kpi_frame = tk.Frame(self, bg=COLORS["bg"])
        kpi_frame.pack(fill="x", padx=16, pady=(14, 10))

        kpi_specs = [
            ("alunos_ativos", "Alunos Ativos", "0 / 0", COLORS["primary"]),
            ("receita_mes", "Receita no Mês", "R$ 0,00", COLORS["secondary"]),
            ("pendentes", "Em Aberto / Atraso", "0 (R$ 0,00)", COLORS["warning"]),
            ("checkins_hoje", "Check-ins Hoje", "0 presenças", "#8B5CF6"),
            ("ticket_medio", "Ticket Médio", "R$ 0,00", "#06B6D4"),
        ]
        for idx, (key, title, initial, accent) in enumerate(kpi_specs):
            kpi_frame.grid_columnconfigure(idx, weight=1, uniform="kpi")
            card = tk.Frame(
                kpi_frame,
                bg=COLORS["surface"],
                highlightbackground=COLORS["border"],
                highlightthickness=1,
            )
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0))
            tk.Frame(card, bg=accent, height=4).pack(fill="x")
            body = tk.Frame(card, bg=COLORS["surface"])
            body.pack(fill="both", expand=True, padx=12, pady=10)
            tk.Label(
                body,
                text=title,
                bg=COLORS["surface"],
                fg=COLORS["text_muted"],
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")
            lbl_val = tk.Label(
                body,
                text=initial,
                bg=COLORS["surface"],
                fg=COLORS["text"],
                font=("Segoe UI", 14, "bold"),
            )
            lbl_val.pack(anchor="w", pady=(4, 0))
            self._kpi_labels[key] = lbl_val

        # 2. Barra de controle de gráficos e relatórios
        chart_card = self.make_card(self)
        chart_card.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        toolbar = tk.Frame(chart_card, bg=COLORS["surface"])
        toolbar.pack(fill="x", padx=14, pady=(10, 6))

        tk.Label(
            toolbar,
            text="Análise Gráfica:",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 8))

        combo = ttk.Combobox(
            toolbar,
            textvariable=self._chart_mode_var,
            values=[label for label, _ in self.CHART_MODES],
            state="readonly",
            width=26,
        )
        combo.pack(side="left", padx=(0, 8))
        combo.bind("<<ComboboxSelected>>", lambda _e: self._render_chart())

        self.make_button(toolbar, "🔄 Atualizar", self.refresh, variant="secondary").pack(side="left", padx=4)
        self.make_button(toolbar, "🖼️ Exportar PNG", self._export_png, variant="neutral").pack(side="right", padx=4)
        self.make_button(toolbar, "📊 Exportar CSV", self._export_csv, variant="neutral").pack(side="right", padx=4)
        self.make_button(toolbar, "📄 Relatório TXT", self._export_txt, variant="primary").pack(side="right", padx=4)

        tk.Frame(chart_card, bg=COLORS["border"], height=1).pack(fill="x", padx=14, pady=(4, 6))

        self._chart_container = tk.Frame(chart_card, bg=COLORS["surface"])
        self._chart_container.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _selected_mode_key(self) -> str:
        label = self._chart_mode_var.get()
        for text, key in self.CHART_MODES:
            if text == label:
                return key
        return "overview"

    def refresh(self) -> None:
        """Recarrega KPIs e gráficos diretamente do MySQL."""
        try:
            kpis = self.db.get_dashboard_kpis()
            self._kpi_labels["alunos_ativos"].configure(
                text=f"{kpis['alunos_ativos']} / {kpis['total_alunos']}"
            )
            self._kpi_labels["receita_mes"].configure(text=f"R$ {kpis['receita_mes']:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            self._kpi_labels["pendentes"].configure(
                text=f"{kpis['pendentes_qtd']} (R$ {kpis['pendentes_valor']:.2f})"
            )
            self._kpi_labels["checkins_hoje"].configure(text=f"{kpis['checkins_hoje']} hoje")
            self._kpi_labels["ticket_medio"].configure(text=f"R$ {kpis['ticket_medio']:.2f}")
            self._render_chart()
        except DatabaseError as exc:
            self.show_error("Erro ao carregar Dashboard", str(exc), exc)

    def _render_chart(self) -> None:
        """Renderiza o gráfico Matplotlib selecionado dentro do container Tkinter."""
        if FigureCanvasTkAgg is None:
            for child in self._chart_container.winfo_children():
                child.destroy()
            tk.Label(
                self._chart_container,
                text="Matplotlib não instalado. Execute: pip install matplotlib",
                bg=COLORS["surface"],
                fg=COLORS["danger"],
                font=("Segoe UI", 11, "bold"),
            ).pack(expand=True)
            return

        try:
            receita = self.db.get_receita_mensal(meses=6)
            planos = self.db.get_alunos_por_plano()
            frequencia = self.db.get_frequencia_semanal(dias=7)
            objetivos = self.db.get_alunos_por_objetivo()

            if self._canvas is not None:
                self._canvas.get_tk_widget().destroy()
                self._canvas = None

            mode = self._selected_mode_key()
            self._current_fig = self.chart_manager.build_figure(
                chart_mode=mode,
                receita_data=receita,
                planos_data=planos,
                frequencia_data=frequencia,
                objetivos_data=objetivos,
            )
            self._canvas = FigureCanvasTkAgg(self._current_fig, master=self._chart_container)
            self._canvas.draw()
            self._canvas.get_tk_widget().pack(fill="both", expand=True)
        except Exception as exc:
            self.show_error("Erro ao gerar gráfico", f"Não foi possível renderizar os gráficos: {exc}", exc)

    def _export_png(self) -> None:
        """Salva o gráfico atual em arquivo PNG."""
        if self._current_fig is None:
            self.show_warning("Aviso", "Nenhum gráfico carregado para exportação.")
            return
        destino = filedialog.asksaveasfilename(
            parent=self,
            title="Salvar Gráfico em PNG",
            defaultextension=".png",
            filetypes=[("Imagem PNG", "*.png")],
            initialfile=f"grafico_academia_{self._selected_mode_key()}.png",
        )
        if not destino:
            return
        try:
            saved = self.chart_manager.export_figure_png(self._current_fig, destino)
            self.show_info("Gráfico Exportado", f"Imagem salva com sucesso em:\n{saved}")
        except Exception as exc:
            self.show_error("Erro ao exportar PNG", str(exc), exc)

    def _export_txt(self) -> None:
        """Gera relatório gerencial completo em arquivo TXT."""
        try:
            kpis = self.db.get_dashboard_kpis()
            alunos = self.db.list_alunos()
            pagamentos = self.db.list_pagamentos()
            path = self.report_generator.gerar_relatorio_txt(kpis, alunos, pagamentos)
            self.show_info("Relatório Gerado", f"Relatório TXT salvo em:\n{path}")
        except Exception as exc:
            self.show_error("Erro ao gerar relatório", str(exc), exc)

    def _export_csv(self) -> None:
        """Exporta relação de alunos em CSV."""
        try:
            alunos = self.db.list_alunos()
            path = self.report_generator.exportar_alunos_csv(alunos)
            self.show_info("CSV Exportado", f"Planilha CSV salva em:\n{path}")
        except Exception as exc:
            self.show_error("Erro ao exportar CSV", str(exc), exc)
