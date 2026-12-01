"""Gerador de relatórios gerenciais em texto (.txt) e planilha (.csv)."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

from config import APP_TITLE, REPORTS_DIR
from models import Aluno, Pagamento


class ReportGenerator:
    """Exporta relatórios operacionais e financeiros da academia."""

    def __init__(self, output_dir: Path | str = REPORTS_DIR) -> None:
        """Define o diretório padrão de saída dos relatórios."""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def gerar_relatorio_txt(
        self,
        kpis: dict[str, Any],
        alunos: list[Aluno],
        pagamentos: list[Pagamento],
        destino: Path | None = None,
    ) -> Path:
        """Gera relatório gerencial completo em formato TXT."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = destino or (self.output_dir / f"relatorio_academia_{timestamp}.txt")
        path.parent.mkdir(parents=True, exist_ok=True)

        linhas = [
            "=" * 72,
            f"{APP_TITLE} — RELATÓRIO GERENCIAL",
            f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            "=" * 72,
            "",
            "1. INDICADORES GERAIS",
            f"   - Total de Alunos Cadastrados : {kpis.get('total_alunos', 0)}",
            f"   - Alunos Ativos               : {kpis.get('alunos_ativos', 0)}",
            f"   - Instrutores Ativos          : {kpis.get('instrutores_ativos', 0)}",
            f"   - Ticket Médio Mensal         : R$ {kpis.get('ticket_medio', 0.0):.2f}",
            f"   - Receita Confirmada (Mês)    : R$ {kpis.get('receita_mes', 0.0):.2f}",
            f"   - Mensalidades em Aberto      : {kpis.get('pendentes_qtd', 0)} (R$ {kpis.get('pendentes_valor', 0.0):.2f})",
            f"   - Mensalidades Atrasadas      : {kpis.get('atrasados_qtd', 0)}",
            f"   - Check-ins Realizados Hoje   : {kpis.get('checkins_hoje', 0)}",
            "",
            "2. ALUNOS MATRICULADOS",
            "-" * 72,
        ]
        if not alunos:
            linhas.append("   Nenhum aluno cadastrado.")
        else:
            for a in alunos:
                imc_txt = f"{a.imc:.1f} ({a.classificacao_imc})" if a.imc else "N/I"
                linhas.append(
                    f"   [{a.id:03d}] {a.nome} | CPF: {a.cpf} | Plano: {a.plano_nome} | "
                    f"Status: {a.status} | Objetivo: {a.objetivo} | IMC: {imc_txt}"
                )

        linhas.extend(["", "3. MENSALIDADES RECENTES / EM ABERTO", "-" * 72])
        if not pagamentos:
            linhas.append("   Nenhuma mensalidade registrada.")
        else:
            for pg in pagamentos[:40]:
                venc = pg.data_vencimento.strftime("%d/%m/%Y") if pg.data_vencimento else "-"
                linhas.append(
                    f"   [{pg.id:03d}] {pg.aluno_nome} | Comp.: {pg.competencia} | "
                    f"Valor: R$ {pg.valor:.2f} | Venc.: {venc} | {pg.forma_pagamento} | Status: {pg.status}"
                )

        linhas.append("=" * 72)
        path.write_text("\n".join(linhas), encoding="utf-8")
        return path

    def exportar_alunos_csv(self, alunos: list[Aluno], destino: Path | None = None) -> Path:
        """Exporta a lista de alunos para arquivo CSV compatível com Excel (UTF-8 BOM)."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = destino or (self.output_dir / f"alunos_{timestamp}.csv")
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", newline="", encoding="utf-8-sig") as fp:
            writer = csv.writer(fp, delimiter=";")
            writer.writerow([
                "ID",
                "Nome",
                "CPF",
                "Telefone",
                "E-mail",
                "Plano",
                "Instrutor",
                "Status",
                "Objetivo",
                "Peso (kg)",
                "Altura (cm)",
                "IMC",
            ])
            for a in alunos:
                writer.writerow([
                    a.id,
                    a.nome,
                    a.cpf,
                    a.telefone,
                    a.email,
                    a.plano_nome,
                    a.instrutor_nome,
                    a.status,
                    a.objetivo,
                    a.peso_kg if a.peso_kg is not None else "",
                    a.altura_cm if a.altura_cm is not None else "",
                    a.imc if a.imc is not None else "",
                ])
        return path
