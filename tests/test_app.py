"""Suíte de testes automatizados para o Gerenciador de Academia."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from charts import ChartManager
from config import DatabaseConfig
from database import DatabaseError, DatabaseManager
from gui import AppGUI, ConfigMySQLDialog
from logger import Logger
from models import (
    Aluno,
    Instrutor,
    Pagamento,
    Plano,
    Treino,
    Usuario,
    cpf_digitos_validos,
    formatar_data_br,
    formatar_telefone,
    hash_password,
    parse_data_br_ou_iso,
    parse_float_positivo,
    validar_e_formatar_cpf,
    validar_email,
    verify_password,
)
from reports import ReportGenerator


class TestModelsAndValidation(unittest.TestCase):
    """Testa modelos de domínio, validações, IMC e hashing de senha."""

    def test_password_hash_and_verify(self) -> None:
        hashed = hash_password("admin123")
        self.assertIn("$", hashed)
        self.assertTrue(verify_password("admin123", hashed))
        self.assertFalse(verify_password("errada", hashed))

    def test_cpf_validation_and_formatting(self) -> None:
        self.assertEqual(validar_e_formatar_cpf("10617283583"), "106.172.835-83")
        self.assertTrue(cpf_digitos_validos("106.172.835-83"))
        self.assertFalse(cpf_digitos_validos("111.111.111-11"))
        with self.assertRaises(ValueError):
            validar_e_formatar_cpf("12345")
        with self.assertRaises(ValueError):
            validar_e_formatar_cpf("00000000000")

    def test_aluno_imc_calculation(self) -> None:
        aluno = Aluno(nome="Teste", peso_kg=80.0, altura_cm=180.0)
        self.assertEqual(aluno.imc, 24.7)
        self.assertEqual(aluno.classificacao_imc, "Peso normal")

        aluno_sem_dados = Aluno(nome="Sem Peso")
        self.assertIsNone(aluno_sem_dados.imc)
        self.assertEqual(aluno_sem_dados.classificacao_imc, "Não informado")

    def test_date_phone_float_email_helpers(self) -> None:
        self.assertEqual(parse_data_br_ou_iso("15/04/1999"), date(1999, 4, 15))
        self.assertEqual(parse_data_br_ou_iso("1999-04-15"), date(1999, 4, 15))
        self.assertEqual(formatar_data_br(date(2026, 11, 30)), "30/11/2026")
        self.assertEqual(formatar_telefone("11991234567"), "(11) 99123-4567")
        self.assertEqual(parse_float_positivo("R$ 119,90", "Valor"), 119.9)
        self.assertEqual(validar_email("Aluno@Academia.COM"), "aluno@academia.com")
        with self.assertRaises(ValueError):
            validar_email("email_invalido")


class TestLogger(unittest.TestCase):
    """Testa gravação, leitura e limpeza do arquivo error.log."""

    def test_logger_writes_and_reads(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = Path(tmpdir) / "error.log"
            logger = Logger(log_path=log_file)
            self.assertTrue(log_file.exists())

            logger.log_info("Inicialização concluída", context="Teste")
            try:
                1 / 0
            except ZeroDivisionError as exc:
                logger.log_exception("Divisão por zero", exc, context="Teste")

            content = logger.read_logs()
            self.assertIn("Inicialização concluída", content)
            self.assertIn("ZeroDivisionError", content)

            logger.clear_logs()
            after_clear = logger.read_logs()
            self.assertNotIn("ZeroDivisionError", after_clear)
            self.assertIn("Arquivo de log limpo", after_clear)

            for handler in list(logger._logger.handlers):
                handler.close()
                logger._logger.removeHandler(handler)


class TestDatabaseManagerMocked(unittest.TestCase):
    """Testa operações CRUD, autenticação e tratamento de erros no DatabaseManager."""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.logger = Logger(log_path=Path(self.tmpdir.name) / "error.log")
        self.db = DatabaseManager(config=DatabaseConfig(), logger=self.logger)

    def tearDown(self) -> None:
        for handler in list(self.logger._logger.handlers):
            handler.close()
            self.logger._logger.removeHandler(handler)
        self.tmpdir.cleanup()

    def test_authenticate_user_success_and_failure(self) -> None:
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.is_connected.return_value = True
        mock_conn.cursor.return_value = mock_cursor
        self.db._conn = mock_conn

        mock_cursor.fetchone.return_value = {
            "id": 1,
            "username": "admin",
            "senha_hash": hash_password("admin123"),
            "nome_completo": "Admin Teste",
            "perfil": "admin",
            "ativo": 1,
            "criado_em": datetime.now(),
        }

        user = self.db.authenticate_user("admin", "admin123")
        self.assertIsNotNone(user)
        assert user is not None
        self.assertEqual(user.username, "admin")

        wrong = self.db.authenticate_user("admin", "senha_errada")
        self.assertIsNone(wrong)
        self.assertIn("Senha incorreta", self.logger.read_logs())

    def test_crud_planos_alunos_pagamentos_treinos(self) -> None:
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.is_connected.return_value = True
        mock_conn.cursor.return_value = mock_cursor
        self.db._conn = mock_conn
        mock_cursor.lastrowid = 42

        plano_id = self.db.create_plano(Plano(nome="Mensal", duracao_dias=30, valor_mensal=99.90))
        self.assertEqual(plano_id, 42)
        self.db.update_plano(Plano(id=42, nome="Mensal Plus", duracao_dias=30, valor_mensal=109.90))
        self.db.delete_plano(42)

        inst_id = self.db.create_instrutor(Instrutor(nome="Carlos", cpf="101.234.567-03"))
        self.assertEqual(inst_id, 42)
        self.db.update_instrutor(Instrutor(id=42, nome="Carlos Silva", cpf="101.234.567-03"))
        self.db.delete_instrutor(42)

        aluno_id = self.db.create_aluno(Aluno(nome="Maria", cpf="106.172.835-83"))
        self.assertEqual(aluno_id, 42)
        self.db.update_aluno(Aluno(id=42, nome="Maria Souza", cpf="106.172.835-83"))
        self.db.delete_aluno(42)

        pg_id = self.db.create_pagamento(Pagamento(aluno_id=1, competencia="2026-11", valor=100.0))
        self.assertEqual(pg_id, 42)
        self.db.marcar_pagamento_pago(42, "PIX")
        self.db.delete_pagamento(42)

        treino_id = self.db.create_treino(Treino(aluno_id=1, nome_ficha="ABC", exercicios="Supino 4x10"))
        self.assertEqual(treino_id, 42)
        self.db.update_treino(Treino(id=42, aluno_id=1, nome_ficha="ABCD", exercicios="Supino 4x8"))
        self.db.delete_treino(42)

        self.assertTrue(mock_conn.commit.called)

    def test_split_sql_statements_handles_schema_file(self) -> None:
        schema_path = PROJECT_ROOT / "schema.sql"
        raw_sql = schema_path.read_text(encoding="utf-8")
        stmts = DatabaseManager._split_sql_statements(raw_sql, "academia_teste")
        self.assertGreaterEqual(len(stmts), 14)
        self.assertTrue(any("CREATE DATABASE IF NOT EXISTS academia_teste" in s for s in stmts))
        self.assertTrue(any("CREATE TABLE IF NOT EXISTS alunos" in s for s in stmts))
        self.assertTrue(any("INSERT IGNORE INTO usuarios" in s for s in stmts))

    def test_mysql_error_logged_to_error_log(self) -> None:
        self.db.config = DatabaseConfig(host="127.0.0.1", port=65500, user="invalid", password="bad")
        ok, msg = self.db.test_connection()
        self.assertFalse(ok)
        self.assertTrue(len(msg) > 0)
        logs = self.logger.read_logs()
        self.assertIn("Teste de conexão MySQL falhou", logs)


class TestEmbeddedSQLiteEndToEnd(unittest.TestCase):
    """Testes reais ponta a ponta usando o modo SQLite embutido (e fallback automático)."""

    def test_auto_fallback_and_full_real_crud_and_gui(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            logger = Logger(log_path=tmp / "error.log")
            sqlite_file = tmp / "academia_teste.db"
            cfg = DatabaseConfig(
                backend="auto",
                host="127.0.0.1",
                port=65500,  # força MySQL inacessível para testar fallback automático
                sqlite_path=str(sqlite_file),
            )
            db = DatabaseManager(config=cfg, logger=logger)
            try:
                db.initialize_database()
                self.assertEqual(db.active_backend, "sqlite")
                self.assertTrue(sqlite_file.exists())

                # 1. Login seed
                admin = db.authenticate_user("admin", "admin123")
                self.assertIsNotNone(admin)
                assert admin is not None
                self.assertEqual(admin.perfil, "admin")
                self.assertIsNotNone(db.authenticate_user("recepcao", "123456"))

                # 2. Planos CRUD
                plano_id = db.create_plano(Plano(nome="Plano Teste E2E", duracao_dias=30, valor_mensal=149.90))
                planos = db.list_planos(busca="Teste E2E")
                self.assertEqual(len(planos), 1)
                db.update_plano(Plano(id=plano_id, nome="Plano Teste Editado", duracao_dias=60, valor_mensal=159.90))
                self.assertEqual(db.list_planos(busca="Editado")[0].valor_mensal, 159.90)

                # 3. Instrutores CRUD
                inst_id = db.create_instrutor(Instrutor(nome="Instrutor E2E", cpf="120.987.639-64"))
                self.assertTrue(any(i.id == inst_id for i in db.list_instrutores()))

                # 4. Alunos CRUD + validação de CPF duplicado logada
                aluno_id = db.create_aluno(
                    Aluno(
                        nome="Aluno E2E",
                        cpf="529.982.247-25",
                        plano_id=plano_id,
                        instrutor_id=inst_id,
                        peso_kg=75.0,
                        altura_cm=175.0,
                    )
                )
                with self.assertRaises(DatabaseError):
                    db.create_aluno(Aluno(nome="Duplicado", cpf="529.982.247-25"))

                # 5. Pagamentos + lote + baixa + Treinos + Check-in + KPIs
                pg_id = db.create_pagamento(
                    Pagamento(aluno_id=aluno_id, plano_id=plano_id, competencia="2027-01", valor=159.90)
                )
                db.marcar_pagamento_pago(pg_id, "PIX")
                lote = db.gerar_mensalidades_mes("2027-02")
                self.assertGreaterEqual(lote, 1)

                treino_id = db.create_treino(
                    Treino(aluno_id=aluno_id, instrutor_id=inst_id, nome_ficha="Ficha E2E", exercicios="Agachamento 4x10")
                )
                self.assertTrue(any(t.id == treino_id for t in db.list_treinos(aluno_id=aluno_id)))
                db.registrar_checkin(aluno_id, "Check-in E2E")

                kpis = db.get_dashboard_kpis()
                self.assertGreaterEqual(kpis["alunos_ativos"], 1)
                self.assertGreaterEqual(kpis["checkins_hoje"], 1)
                self.assertGreater(len(db.get_receita_mensal()), 0)
                self.assertGreater(len(db.get_alunos_por_plano()), 0)
                self.assertEqual(len(db.get_frequencia_semanal(7)), 7)
                self.assertGreater(len(db.get_status_pagamentos()), 0)

                # 6. GUI real conectada ao SQLite embutido
                app = AppGUI(db=db, logger=logger)
                try:
                    app.open_login_window()
                    app.open_main_window(admin)
                    assert app.main_window is not None
                    for key in ("dashboard", "alunos", "planos", "instrutores", "pagamentos", "treinos", "sistema"):
                        app.main_window.select_view(key)
                    app.root.update_idletasks()
                finally:
                    app.quit_app()

                # 7. Exclusões em cascata e limpeza
                db.delete_aluno(aluno_id)
                db.delete_instrutor(inst_id)
                db.delete_plano(plano_id)
            finally:
                db.disconnect()
                for handler in list(logger._logger.handlers):
                    handler.close()
                    logger._logger.removeHandler(handler)


class TestChartsAndReports(unittest.TestCase):
    """Testa geração de gráficos Matplotlib e relatórios TXT/CSV."""

    def test_build_all_chart_modes_and_export(self) -> None:
        cm = ChartManager()
        receita = [{"competencia": "2026-10", "pago": 850.0, "aberto": 120.0}]
        planos = [{"plano": "Mensal", "total": 5}, {"plano": "Anual", "total": 7}]
        freq = [{"dia": "29/11", "total": 12}, {"dia": "30/11", "total": 15}]
        objetivos = [{"objetivo": "Hipertrofia", "total": 8}]

        for mode in ("overview", "receita", "planos", "frequencia", "objetivos"):
            fig = cm.build_figure(mode, receita, planos, freq, objetivos)
            self.assertGreater(len(fig.axes), 0)

        # Modo com listas vazias não deve falhar
        fig_empty = cm.build_figure("overview", [], [], [], [])
        self.assertEqual(len(fig_empty.axes), 4)

        with tempfile.TemporaryDirectory() as tmpdir:
            png_path = cm.export_figure_png(fig_empty, Path(tmpdir) / "chart.png")
            self.assertTrue(png_path.exists())
            self.assertGreater(png_path.stat().st_size, 0)

    def test_report_generator_txt_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            rg = ReportGenerator(output_dir=tmpdir)
            kpis = {
                "total_alunos": 2,
                "alunos_ativos": 2,
                "instrutores_ativos": 1,
                "ticket_medio": 100.0,
                "receita_mes": 200.0,
                "pendentes_qtd": 0,
                "pendentes_valor": 0.0,
                "atrasados_qtd": 0,
                "checkins_hoje": 1,
            }
            alunos = [
                Aluno(id=1, nome="Ana", cpf="106.172.835-83", plano_nome="Mensal", peso_kg=60.0, altura_cm=165.0)
            ]
            pagamentos = [
                Pagamento(id=1, aluno_nome="Ana", competencia="2026-11", valor=100.0, status="Pago")
            ]

            txt = rg.gerar_relatorio_txt(kpis, alunos, pagamentos)
            csv_file = rg.exportar_alunos_csv(alunos)
            self.assertTrue(txt.exists())
            self.assertTrue(csv_file.exists())
            self.assertIn("Ana", txt.read_text(encoding="utf-8"))
            self.assertIn("106.172.835-83", csv_file.read_text(encoding="utf-8-sig"))


class TestGUISmoke(unittest.TestCase):
    """Smoke test da interface Tkinter: instanciação de LoginWindow, MainWindow e todas as views."""

    def test_login_and_main_windows_initialize_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = Logger(log_path=Path(tmpdir) / "error.log")
            mock_db = MagicMock(spec=DatabaseManager)
            mock_db.config = DatabaseConfig()
            mock_db.active_backend = "sqlite"
            mock_db.backend_label = "Local Embutido (academia.db)"
            mock_db.is_connected = True
            mock_db.get_dashboard_kpis.return_value = {
                "total_alunos": 2,
                "alunos_ativos": 2,
                "instrutores_ativos": 1,
                "receita_mes": 199.8,
                "pendentes_qtd": 1,
                "pendentes_valor": 99.9,
                "atrasados_qtd": 0,
                "checkins_hoje": 3,
                "ticket_medio": 99.9,
            }
            mock_db.get_receita_mensal.return_value = [{"competencia": "2026-11", "pago": 199.8, "aberto": 99.9}]
            mock_db.get_alunos_por_plano.return_value = [{"plano": "Mensal", "total": 2}]
            mock_db.get_frequencia_semanal.return_value = [{"dia": "30/11", "total": 3}]
            mock_db.get_alunos_por_objetivo.return_value = [{"objetivo": "Hipertrofia", "total": 2}]
            mock_db.list_planos.return_value = [Plano(id=1, nome="Mensal", duracao_dias=30, valor_mensal=99.9)]
            mock_db.list_instrutores.return_value = [Instrutor(id=1, nome="Lucas", cpf="101.234.567-03")]
            mock_db.list_alunos.return_value = [
                Aluno(id=1, nome="Gabriel", cpf="106.172.835-83", plano_id=1, plano_nome="Mensal", instrutor_id=1, instrutor_nome="Lucas")
            ]
            mock_db.list_pagamentos.return_value = []
            mock_db.list_treinos.return_value = []
            mock_db.list_frequencia.return_value = []
            mock_db.list_usuarios.return_value = [
                Usuario(id=1, username="admin", nome_completo="Admin", perfil="admin", ativo=True)
            ]

            app = AppGUI(db=mock_db, logger=logger)
            try:
                app.open_login_window()
                self.assertIsNotNone(app.login_window)
                assert app.login_window is not None
                dlg = ConfigMySQLDialog(app.login_window, mock_db, logger)
                dlg.destroy()

                admin = Usuario(id=1, username="admin", nome_completo="Admin", perfil="admin", ativo=True)
                app.open_main_window(admin)
                self.assertIsNone(app.login_window)
                self.assertIsNotNone(app.main_window)
                assert app.main_window is not None
                for view_key in ("dashboard", "alunos", "planos", "instrutores", "pagamentos", "treinos", "sistema"):
                    app.main_window.select_view(view_key)
                app.root.update_idletasks()
            finally:
                app.quit_app()
                for handler in list(logger._logger.handlers):
                    handler.close()
                    logger._logger.removeHandler(handler)


if __name__ == "__main__":
    unittest.main()
