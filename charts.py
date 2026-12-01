"""Gerador de gráficos analíticos com Matplotlib integrados ao Tkinter (POO)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("TkAgg")
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from config import COLORS


class ChartManager:
    """Responsável por construir gráficos gerenciais da academia usando Matplotlib."""

    PALETTE = ["#10B981", "#3B82F6", "#F59E0B", "#8B5CF6", "#EC4899", "#06B6D4"]

    def build_figure(
        self,
        chart_mode: str,
        receita_data: list[dict[str, Any]],
        planos_data: list[dict[str, Any]],
        frequencia_data: list[dict[str, Any]],
        objetivos_data: list[dict[str, Any]],
        figsize: tuple[float, float] = (10.5, 5.6),
    ) -> Figure:
        """Constrói uma Figure Matplotlib de acordo com o modo selecionado."""
        fig = Figure(figsize=figsize, dpi=100, facecolor=COLORS["surface"])

        if chart_mode == "receita":
            ax = fig.add_subplot(111)
            self._plot_receita(ax, receita_data)
        elif chart_mode == "planos":
            ax = fig.add_subplot(111)
            self._plot_planos(ax, planos_data)
        elif chart_mode == "frequencia":
            ax = fig.add_subplot(111)
            self._plot_frequencia(ax, frequencia_data)
        elif chart_mode == "objetivos":
            ax = fig.add_subplot(111)
            self._plot_objetivos(ax, objetivos_data)
        else:
            axes = fig.subplots(2, 2)
            self._plot_receita(axes[0, 0], receita_data)
            self._plot_planos(axes[0, 1], planos_data)
            self._plot_frequencia(axes[1, 0], frequencia_data)
            self._plot_objetivos(axes[1, 1], objetivos_data)

        fig.tight_layout(pad=2.2)
        return fig

    @staticmethod
    def _style_axis(ax: Axes, title: str) -> None:
        """Aplica estilo visual limpo padrão nos eixos."""
        ax.set_facecolor("#FFFFFF")
        ax.set_title(title, fontsize=10.5, fontweight="bold", color=COLORS["text"], pad=10)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(COLORS["border"])
        ax.spines["bottom"].set_color(COLORS["border"])
        ax.tick_params(colors=COLORS["text_muted"], labelsize=8.5)

    @staticmethod
    def _empty_state(ax: Axes, title: str, msg: str = "Sem dados registrados") -> None:
        """Exibe mensagem amigável quando não há dados para o gráfico."""
        ax.set_facecolor("#FFFFFF")
        ax.set_title(title, fontsize=10.5, fontweight="bold", color=COLORS["text"], pad=10)
        ax.text(
            0.5,
            0.5,
            msg,
            ha="center",
            va="center",
            fontsize=10,
            color=COLORS["text_muted"],
            transform=ax.transAxes,
        )
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)

    def _plot_receita(self, ax: Axes, data: list[dict[str, Any]]) -> None:
        """Gráfico de barras comparando receita paga e valores em aberto por mês."""
        title = "Receita Mensal (Pago vs Em Aberto)"
        if not data:
            self._empty_state(ax, title)
            return

        self._style_axis(ax, title)
        meses = [d["competencia"] for d in data]
        pagos = np.array([d["pago"] for d in data], dtype=float)
        abertos = np.array([d["aberto"] for d in data], dtype=float)

        x = np.arange(len(meses))
        largura = 0.36
        barras_pago = ax.bar(x - largura / 2, pagos, width=largura, label="Pago", color=COLORS["primary"])
        barras_aberto = ax.bar(x + largura / 2, abertos, width=largura, label="Pendente/Atrasado", color=COLORS["warning"])

        ax.set_xticks(x)
        ax.set_xticklabels(meses)
        ax.set_ylabel("Valor (R$)", fontsize=8.5, color=COLORS["text_muted"])
        ax.grid(axis="y", linestyle="--", alpha=0.35, color=COLORS["border"])
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8, loc="upper left")

        max_val = max(float(pagos.max(initial=0)), float(abertos.max(initial=0)), 1.0)
        ax.set_ylim(0, max_val * 1.24)

        for barra in barras_pago:
            h = barra.get_height()
            if h > 0:
                ax.annotate(
                    f"R${h:.0f}",
                    xy=(barra.get_x() + barra.get_width() / 2, h),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                    color=COLORS["text"],
                )
        for barra in barras_aberto:
            h = barra.get_height()
            if h > 0:
                ax.annotate(
                    f"R${h:.0f}",
                    xy=(barra.get_x() + barra.get_width() / 2, h),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                    color=COLORS["text_muted"],
                )

    def _plot_planos(self, ax: Axes, data: list[dict[str, Any]]) -> None:
        """Gráfico de rosca com distribuição de alunos ativos por plano."""
        title = "Alunos Ativos por Plano"
        if not data:
            self._empty_state(ax, title)
            return

        ax.set_title(title, fontsize=10.5, fontweight="bold", color=COLORS["text"], pad=10)
        labels = [f"{d['plano']} ({d['total']})" for d in data]
        sizes = [d["total"] for d in data]
        colors = [self.PALETTE[i % len(self.PALETTE)] for i in range(len(data))]

        wedges, _, autotexts = ax.pie(
            sizes,
            labels=None,
            autopct="%1.0f%%",
            pctdistance=0.76,
            startangle=140,
            colors=colors,
            wedgeprops={"width": 0.44, "edgecolor": "white", "linewidth": 2},
        )
        for txt in autotexts:
            txt.set_color("white")
            txt.set_fontsize(8)
            txt.set_fontweight("bold")

        total_alunos = sum(sizes)
        ax.text(
            0,
            0,
            f"{total_alunos}\nativos",
            ha="center",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color=COLORS["text"],
        )
        ax.legend(
            wedges,
            labels,
            loc="center left",
            bbox_to_anchor=(0.92, 0.5),
            frameon=False,
            fontsize=8,
        )

    def _plot_frequencia(self, ax: Axes, data: list[dict[str, Any]]) -> None:
        """Gráfico de colunas + linha de tendência com check-ins dos últimos dias."""
        title = "Frequência Diária (Últimos 7 Dias)"
        if not data:
            self._empty_state(ax, title)
            return

        self._style_axis(ax, title)
        dias = [d["dia"] for d in data]
        totais = np.array([d["total"] for d in data], dtype=float)
        x = np.arange(len(dias))

        bars = ax.bar(x, totais, width=0.52, color=COLORS["secondary"], alpha=0.88, label="Check-ins")
        media = float(np.mean(totais)) if len(totais) else 0.0
        ax.axhline(media, color=COLORS["danger"], linestyle="--", linewidth=1.2, label=f"Média ({media:.1f})")

        ax.set_xticks(x)
        ax.set_xticklabels(dias)
        ax.set_ylabel("Presenças", fontsize=8.5, color=COLORS["text_muted"])
        ax.grid(axis="y", linestyle="--", alpha=0.35, color=COLORS["border"])
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8, loc="upper left")

        max_val = max(float(totais.max(initial=0)), 1.0)
        ax.set_ylim(0, max_val * 1.28)
        for bar in bars:
            h = int(bar.get_height())
            ax.annotate(
                str(h),
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
                fontweight="bold",
                color=COLORS["text"],
            )

    def _plot_objetivos(self, ax: Axes, data: list[dict[str, Any]]) -> None:
        """Gráfico de barras horizontais mostrando objetivos dos alunos."""
        title = "Alunos por Objetivo de Treino"
        if not data:
            self._empty_state(ax, title)
            return

        self._style_axis(ax, title)
        objetivos = [d["objetivo"] for d in data][::-1]
        totais = [d["total"] for d in data][::-1]
        y = np.arange(len(objetivos))
        colors = [self.PALETTE[i % len(self.PALETTE)] for i in range(len(objetivos))]

        bars = ax.barh(y, totais, height=0.55, color=colors)
        ax.set_yticks(y)
        ax.set_yticklabels(objetivos, fontsize=8.5)
        ax.set_xlabel("Quantidade de Alunos", fontsize=8.5, color=COLORS["text_muted"])
        ax.grid(axis="x", linestyle="--", alpha=0.35, color=COLORS["border"])
        ax.set_axisbelow(True)

        max_val = max(totais, default=1)
        ax.set_xlim(0, max_val * 1.22)
        for bar in bars:
            w = int(bar.get_width())
            ax.annotate(
                str(w),
                xy=(w, bar.get_y() + bar.get_height() / 2),
                xytext=(4, 0),
                textcoords="offset points",
                ha="left",
                va="center",
                fontsize=8,
                fontweight="bold",
                color=COLORS["text"],
            )

    @staticmethod
    def export_figure_png(fig: Figure, destino: Path | str) -> Path:
        """Salva a Figure atual em imagem PNG de alta resolução."""
        path = Path(destino)
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor())
        return path
