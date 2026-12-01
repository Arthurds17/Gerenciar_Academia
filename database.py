"""Camada de acesso ao banco de dados (MySQL + SQLite embutido) e CRUD em POO."""

from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Generator, Iterable, Optional

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
    from mysql.connector import errorcode
except ImportError as exc:  # pragma: no cover - tratado no modo SQLite/UI
    mysql = None  # type: ignore[assignment]
    MySQLError = Exception  # type: ignore[misc, assignment]
    errorcode = None  # type: ignore[assignment]
    _MYSQL_IMPORT_ERROR = exc
else:
    _MYSQL_IMPORT_ERROR = None

from config import DatabaseConfig, SCHEMA_FILE, SQLITE_DB_FILE
from logger import Logger
from models import (
    Aluno,
    Frequencia,
    Instrutor,
    Pagamento,
    Plano,
    Treino,
    Usuario,
    hash_password,
    verify_password,
)


class DatabaseError(Exception):
    """Exceção amigável para falhas de banco de dados já registradas no log."""


def _to_date(value: Any) -> Optional[date]:
    """Converte strings ISO ou objetos date/datetime para date."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    texto = str(value).strip()[:10]
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        return None


def _to_datetime(value: Any) -> Optional[datetime]:
    """Converte strings ISO ou objetos datetime para datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    texto = str(value).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, fmt)
        except ValueError:
            continue
    return None


class _SqliteCursorAdapter:
    """Adapta um cursor sqlite3 para expor a mesma interface do cursor MySQL."""

    def __init__(self, raw_cursor: sqlite3.Cursor) -> None:
        self._raw = raw_cursor

    @staticmethod
    def _translate_sql(query: str) -> str:
        return query.replace("%s", "?")

    @staticmethod
    def _normalize_params(params: Optional[Iterable[Any]]) -> tuple[Any, ...]:
        if not params:
            return ()
        normalized: list[Any] = []
        for item in params:
            if isinstance(item, datetime):
                normalized.append(item.strftime("%Y-%m-%d %H:%M:%S"))
            elif isinstance(item, date):
                normalized.append(item.isoformat())
            else:
                normalized.append(item)
        return tuple(normalized)

    def execute(self, query: str, params: Optional[Iterable[Any]] = None) -> None:
        sql = self._translate_sql(query)
        norm = self._normalize_params(params)
        if norm:
            self._raw.execute(sql, norm)
        else:
            self._raw.execute(sql)

    def fetchone(self) -> Optional[dict[str, Any]]:
        row = self._raw.fetchone()
        if row is None:
            return None
        return dict(row) if isinstance(row, sqlite3.Row) else row

    def fetchall(self) -> list[dict[str, Any]]:
        rows = self._raw.fetchall()
        return [dict(r) if isinstance(r, sqlite3.Row) else r for r in rows]

    @property
    def lastrowid(self) -> int:
        return int(self._raw.lastrowid or 0)

    def close(self) -> None:
        self._raw.close()


class DatabaseManager:
    """Gerencia conexão MySQL ou SQLite embutido, inicialização e CRUD completo."""

    def __init__(
        self,
        config: Optional[DatabaseConfig] = None,
        logger: Optional[Logger] = None,
    ) -> None:
        """Inicializa o gerenciador com configuração híbrida e logger."""
        self.config = config or DatabaseConfig()
        self.logger = logger or Logger.get_instance()
        self._conn: Any = None
        self._active_backend: str = (
            "sqlite" if self.config.backend == "sqlite" else "mysql"
        )

    @staticmethod
    def _ensure_driver_available() -> None:
        if mysql is None:
            raise DatabaseError(
                "Biblioteca 'mysql-connector-python' não está instalada. "
                f"Execute: pip install -r requirements.txt ({_MYSQL_IMPORT_ERROR})"
            )

    @staticmethod
    def _sanitize_db_name(name: str) -> str:
        clean = re.sub(r"[^A-Za-z0-9_]", "", name or "")
        return clean or "academia_db"

    @property
    def active_backend(self) -> str:
        """Retorna o motor de banco ativo no momento ('mysql' ou 'sqlite')."""
        return self._active_backend

    @property
    def backend_label(self) -> str:
        """Descrição curta e amigável do banco em uso para exibição na interface."""
        if self._active_backend == "sqlite":
            nome_arquivo = Path(self.config.sqlite_path or SQLITE_DB_FILE).name
            return f"Local Embutido ({nome_arquivo})"
        return f"MySQL ({self.config.database}@{self.config.host})"

    @property
    def is_connected(self) -> bool:
        """Indica se há uma conexão ativa no momento."""
        if self._conn is None:
            return False
        if self._active_backend == "sqlite":
            return True
        try:
            return bool(self._conn.is_connected())
        except Exception:
            return False

    def connect(self, use_database: bool = True) -> Any:
        """Abre ou reutiliza a conexão ativa (MySQL ou SQLite embutido)."""
        if self._active_backend == "sqlite":
            return self._connect_sqlite()
        return self._connect_mysql(use_database=use_database)

    def _connect_sqlite(self) -> sqlite3.Connection:
        """Abre conexão com o banco SQLite local embutido dentro do projeto."""
        if self._conn is not None and isinstance(self._conn, sqlite3.Connection):
            return self._conn
        db_path = Path(self.config.sqlite_path or SQLITE_DB_FILE)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        self._conn = conn
        self._active_backend = "sqlite"
        return conn

    def _connect_mysql(self, use_database: bool = True, timeout: int = 4) -> Any:
        """Abre ou reutiliza a conexão com o servidor MySQL."""
        self._ensure_driver_available()
        if self._conn is not None and not isinstance(self._conn, sqlite3.Connection):
            try:
                if self._conn.is_connected():
                    self._conn.ping(reconnect=True, attempts=2, delay=1)
                    return self._conn
            except Exception:
                self._conn = None

        kwargs: dict[str, Any] = {
            "host": self.config.host,
            "port": int(self.config.port),
            "user": self.config.user,
            "password": self.config.password,
            "charset": "utf8mb4",
            "use_unicode": True,
            "connection_timeout": timeout,
            "autocommit": False,
        }
        if use_database:
            kwargs["database"] = self._sanitize_db_name(self.config.database)

        try:
            self._conn = mysql.connector.connect(**kwargs)
            self._active_backend = "mysql"
            return self._conn
        except MySQLError as exc:
            self.logger.log_exception(
                f"Falha ao conectar ao MySQL ({self.config.host}:{self.config.port})",
                exc,
                context="DatabaseManager.connect",
            )
            raise DatabaseError(self._translate_db_error(exc)) from exc

    def disconnect(self) -> None:
        """Fecha a conexão ativa com segurança."""
        if self._conn is not None:
            try:
                if isinstance(self._conn, sqlite3.Connection):
                    self._conn.close()
                elif self._conn.is_connected():
                    self._conn.close()
            except Exception as exc:
                self.logger.log_exception(
                    "Erro ao fechar conexão com banco de dados.",
                    exc,
                    context="DatabaseManager.disconnect",
                )
            finally:
                self._conn = None

    def test_connection(self, config: Optional[DatabaseConfig] = None) -> tuple[bool, str]:
        """Testa conectividade MySQL ou SQLite sem alterar a conexão atual se falhar."""
        cfg = config or self.config
        if cfg.backend == "sqlite":
            db_path = Path(cfg.sqlite_path or SQLITE_DB_FILE)
            try:
                db_path.parent.mkdir(parents=True, exist_ok=True)
                conn = sqlite3.connect(str(db_path))
                ver = conn.execute("SELECT sqlite_version()").fetchone()[0]
                conn.close()
                return True, f"Banco embutido pronto (SQLite {ver} em {db_path.name})."
            except sqlite3.Error as exc:
                self.logger.log_exception("Erro ao testar SQLite embutido", exc, context="DatabaseManager")
                return False, f"Erro no banco embutido: {exc}"

        self._ensure_driver_available()
        test_conn = None
        try:
            test_conn = mysql.connector.connect(
                host=cfg.host,
                port=int(cfg.port),
                user=cfg.user,
                password=cfg.password,
                connection_timeout=3,
            )
            cursor = test_conn.cursor()
            cursor.execute("SELECT VERSION()")
            version = cursor.fetchone()[0]
            cursor.close()
            return True, f"Conexão MySQL bem-sucedida (MySQL {version})."
        except MySQLError as exc:
            self.logger.log_exception(
                f"Teste de conexão MySQL falhou para {cfg.user}@{cfg.host}:{cfg.port}",
                exc,
                context="DatabaseManager.test_connection",
            )
            return False, self._translate_db_error(exc)
        finally:
            if test_conn is not None:
                try:
                    test_conn.close()
                except Exception:
                    pass

    @contextmanager
    def _cursor(self, dictionary: bool = True) -> Generator[Any, None, None]:
        """Context manager transacional unificado para MySQL e SQLite."""
        conn = self.connect(use_database=True)
        if self._active_backend == "sqlite":
            raw_cursor = conn.cursor()
            cursor: Any = _SqliteCursorAdapter(raw_cursor)
        else:
            cursor = conn.cursor(dictionary=dictionary)

        try:
            yield cursor
            conn.commit()
        except (MySQLError, sqlite3.Error) as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            self.logger.log_exception(
                f"Erro de execução SQL ({self._active_backend}).",
                exc,
                context="DatabaseManager._cursor",
            )
            raise DatabaseError(self._translate_db_error(exc)) from exc
        except Exception as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            self.logger.log_exception(
                "Erro inesperado durante transação no banco.",
                exc,
                context="DatabaseManager._cursor",
            )
            raise
        finally:
            cursor.close()

    @staticmethod
    def _translate_db_error(exc: Exception) -> str:
        """Converte códigos de erro MySQL ou SQLite em mensagens claras em português."""
        if isinstance(exc, sqlite3.IntegrityError):
            msg = str(exc).lower()
            if "cpf" in msg:
                return "Já existe um cadastro registrado com este CPF."
            if "username" in msg:
                return "Já existe um usuário com este login."
            if "nome" in msg:
                return "Já existe um registro com este nome."
            if "foreign key" in msg:
                return "Operação bloqueada por integridade referencial entre tabelas."
            return "Registro duplicado ou violação de integridade no banco local."

        errno = getattr(exc, "errno", None)
        if errorcode is not None and errno is not None:
            if errno == errorcode.ER_ACCESS_DENIED_ERROR:
                return "Usuário ou senha do MySQL inválidos."
            if errno == errorcode.ER_BAD_DB_ERROR:
                return "Banco de dados não encontrado no MySQL."
            if errno == errorcode.ER_DUP_ENTRY:
                msg = str(exc).lower()
                if "cpf" in msg:
                    return "Já existe um cadastro registrado com este CPF."
                if "username" in msg:
                    return "Já existe um usuário com este login."
                if "nome" in msg:
                    return "Já existe um registro com este nome."
                return "Registro duplicado: já existe um item com estes dados."
            if errno in (errorcode.ER_ROW_IS_REFERENCED_2, errorcode.ER_NO_REFERENCED_ROW_2):
                return "Operação bloqueada por integridade referencial entre tabelas."
        msg_lower = str(exc).lower()
        if "can't connect" in msg_lower or "refused" in msg_lower or "2003" in msg_lower:
            return (
                "Não foi possível conectar ao servidor MySQL. "
                "Verifique se o serviço MySQL está ativo ou utilize o Modo Local Embutido (SQLite)."
            )
        return f"Erro no banco de dados: {exc}"

    def initialize_database(self, schema_path: Path = SCHEMA_FILE) -> None:
        """Inicializa o motor escolhido (auto: tenta MySQL e cai para SQLite embutido)."""
        self.disconnect()
        mode = (self.config.backend or "auto").lower()

        if mode == "sqlite":
            self._initialize_sqlite()
            return

        if mode == "mysql":
            self._initialize_mysql(schema_path)
            return

        # Modo automático: tenta MySQL primeiro; se indisponível, usa SQLite embutido
        try:
            self._initialize_mysql(schema_path, timeout=2)
        except DatabaseError:
            self.disconnect()
            self.logger.log_info(
                "Servidor MySQL indisponível/não configurado; ativando banco local embutido (SQLite).",
                context="DatabaseManager.initialize_database",
            )
            self._initialize_sqlite()

    def _initialize_mysql(self, schema_path: Path = SCHEMA_FILE, timeout: int = 4) -> None:
        """Cria banco, tabelas e seed inicial no servidor MySQL usando schema.sql."""
        self._ensure_driver_available()
        self._active_backend = "mysql"
        db_name = self._sanitize_db_name(self.config.database)
        conn = self._connect_mysql(use_database=False, timeout=timeout)
        cursor = conn.cursor()
        try:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{db_name}`")
            conn.commit()
        except MySQLError as exc:
            self.logger.log_exception(
                "Falha ao criar/selecionar banco de dados MySQL.",
                exc,
                context="DatabaseManager._initialize_mysql",
            )
            raise DatabaseError(self._translate_db_error(exc)) from exc
        finally:
            cursor.close()
            self.disconnect()

        if not schema_path.exists():
            raise DatabaseError(f"Arquivo de esquema SQL não encontrado: {schema_path}")

        raw_sql = schema_path.read_text(encoding="utf-8")
        statements = self._split_sql_statements(raw_sql, db_name)

        ddl_statements = [
            stmt
            for stmt in statements
            if not stmt.upper().startswith("INSERT")
            and not stmt.upper().startswith("CREATE DATABASE")
            and not stmt.upper().startswith("USE ")
        ]
        seed_statements = [
            stmt for stmt in statements if stmt.upper().startswith("INSERT")
        ]

        conn = self._connect_mysql(use_database=True, timeout=timeout)
        cursor = conn.cursor()
        try:
            for stmt in ddl_statements:
                cursor.execute(stmt)
            conn.commit()

            cursor.execute("SELECT COUNT(*) FROM usuarios")
            total_users = cursor.fetchone()[0]
            if total_users == 0:
                for stmt in seed_statements:
                    cursor.execute(stmt)
                conn.commit()
                self.logger.log_info(
                    f"Banco MySQL '{db_name}' inicializado com dados de demonstração.",
                    context="DatabaseManager._initialize_mysql",
                )
        except MySQLError as exc:
            conn.rollback()
            self.logger.log_exception(
                "Erro ao aplicar schema.sql no MySQL.",
                exc,
                context="DatabaseManager._initialize_mysql",
            )
            raise DatabaseError(self._translate_db_error(exc)) from exc
        finally:
            cursor.close()

    def _initialize_sqlite(self) -> None:
        """Cria esquema SQLite embutido (academia.db) e popula seed se vazio."""
        self._active_backend = "sqlite"
        conn = self._connect_sqlite()
        try:
            conn.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS usuarios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    senha_hash TEXT NOT NULL,
                    nome_completo TEXT NOT NULL,
                    perfil TEXT NOT NULL DEFAULT 'recepcao',
                    ativo INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );

                CREATE TABLE IF NOT EXISTS planos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL UNIQUE,
                    duracao_dias INTEGER NOT NULL DEFAULT 30,
                    valor_mensal REAL NOT NULL,
                    descricao TEXT NOT NULL DEFAULT '',
                    ativo INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );

                CREATE TABLE IF NOT EXISTS instrutores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    cpf TEXT NOT NULL UNIQUE,
                    especialidade TEXT NOT NULL,
                    cref TEXT NOT NULL DEFAULT '',
                    telefone TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL DEFAULT '',
                    turno TEXT NOT NULL DEFAULT 'Integral',
                    ativo INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );

                CREATE TABLE IF NOT EXISTS alunos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    cpf TEXT NOT NULL UNIQUE,
                    data_nascimento TEXT NULL,
                    telefone TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL DEFAULT '',
                    plano_id INTEGER NULL REFERENCES planos(id) ON DELETE SET NULL ON UPDATE CASCADE,
                    instrutor_id INTEGER NULL REFERENCES instrutores(id) ON DELETE SET NULL ON UPDATE CASCADE,
                    data_matricula TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Ativo',
                    peso_kg REAL NULL,
                    altura_cm REAL NULL,
                    objetivo TEXT NOT NULL DEFAULT 'Hipertrofia',
                    observacoes TEXT NOT NULL DEFAULT '',
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );

                CREATE TABLE IF NOT EXISTS pagamentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    aluno_id INTEGER NOT NULL REFERENCES alunos(id) ON DELETE CASCADE ON UPDATE CASCADE,
                    plano_id INTEGER NULL REFERENCES planos(id) ON DELETE SET NULL ON UPDATE CASCADE,
                    competencia TEXT NOT NULL,
                    valor REAL NOT NULL,
                    data_vencimento TEXT NOT NULL,
                    data_pagamento TEXT NULL,
                    forma_pagamento TEXT NOT NULL DEFAULT 'PIX',
                    status TEXT NOT NULL DEFAULT 'Pendente',
                    observacoes TEXT NOT NULL DEFAULT '',
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );

                CREATE TABLE IF NOT EXISTS treinos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    aluno_id INTEGER NOT NULL REFERENCES alunos(id) ON DELETE CASCADE ON UPDATE CASCADE,
                    instrutor_id INTEGER NULL REFERENCES instrutores(id) ON DELETE SET NULL ON UPDATE CASCADE,
                    nome_ficha TEXT NOT NULL,
                    objetivo TEXT NOT NULL DEFAULT 'Hipertrofia',
                    divisao TEXT NOT NULL DEFAULT 'ABC',
                    dias_semana TEXT NOT NULL DEFAULT 'Seg / Qua / Sex',
                    exercicios TEXT NOT NULL,
                    ativo INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );

                CREATE TABLE IF NOT EXISTS frequencia (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    aluno_id INTEGER NOT NULL REFERENCES alunos(id) ON DELETE CASCADE ON UPDATE CASCADE,
                    data_hora TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                    observacao TEXT NOT NULL DEFAULT ''
                );
                """
            )
            total_users = conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
            if total_users == 0:
                self._seed_sqlite_data(conn)
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            self.logger.log_exception(
                "Erro ao inicializar banco SQLite embutido.",
                exc,
                context="DatabaseManager._initialize_sqlite",
            )
            raise DatabaseError(self._translate_db_error(exc)) from exc

    def _seed_sqlite_data(self, conn: sqlite3.Connection) -> None:
        """Popula o banco local SQLite com dados realistas na primeira execução."""
        hoje = date.today()
        agora = datetime.now()

        def comp_mes(meses_atras: int) -> str:
            ano = hoje.year
            mes = hoje.month - meses_atras
            while mes <= 0:
                mes += 12
                ano -= 1
            return f"{ano:04d}-{mes:02d}"

        conn.executemany(
            "INSERT INTO usuarios (id, username, senha_hash, nome_completo, perfil, ativo) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, "admin", "a1b2c3d4e5f60718293a4b5c6d7e8f90$44138abc921d1c95bb573a09516cd4c82e8271fc3d9604b7c5f7f1bf26b6292d", "Administrador IronPulse", "admin", 1),
                (2, "recepcao", "0f1e2d3c4b5a69788796a5b4c3d2e1f0$626a46dc30793431a3c832f3de59d9ff5052fef2aa10f220a193358d7b74753f", "Atendente Recepção", "recepcao", 1),
            ],
        )

        conn.executemany(
            "INSERT INTO planos (id, nome, duracao_dias, valor_mensal, descricao, ativo) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, "Mensal Musculação", 30, 119.90, "Acesso livre à área de musculação e cardio.", 1),
                (2, "Trimestral Plus", 90, 104.90, "Musculação + aulas coletivas e avaliação física.", 1),
                (3, "Semestral Performance", 180, 94.90, "Acesso completo + acompanhamento quinzenal de ficha.", 1),
                (4, "Anual VIP Black", 365, 84.90, "Acesso irrestrito, todas as modalidades e convidado 2x/mês.", 1),
            ],
        )

        conn.executemany(
            "INSERT INTO instrutores (id, nome, cpf, especialidade, cref, telefone, email, turno, ativo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "Lucas Almeida", "101.234.567-03", "Musculação", "CREF 045120-G/SP", "(11) 99123-4501", "lucas.almeida@ironpulse.com", "Manhã", 1),
                (2, "Camila Ferreira", "102.469.134-95", "Treinamento Funcional", "CREF 052811-G/SP", "(11) 99234-5602", "camila.ferreira@ironpulse.com", "Tarde", 1),
                (3, "Rafael Souza", "103.703.701-47", "Cross Training", "CREF 061390-G/SP", "(11) 99345-6703", "rafael.souza@ironpulse.com", "Noite", 1),
                (4, "Juliana Costa", "104.938.268-40", "Pilates / Mobilidade", "CREF 070244-G/SP", "(11) 99456-7804", "juliana.costa@ironpulse.com", "Integral", 1),
            ],
        )

        alunos_seed = [
            (1, "Gabriel Henrique Silva", "106.172.835-83", "1999-04-15", "(11) 98111-2201", "gabriel.silva@email.com", 4, 1, (hoje - timedelta(days=180)).isoformat(), "Ativo", 78.5, 177.0, "Hipertrofia", "Treina no período da manhã."),
            (2, "Mariana Oliveira Santos", "107.407.402-53", "2001-08-22", "(11) 98222-3302", "mariana.santos@email.com", 2, 2, (hoje - timedelta(days=140)).isoformat(), "Ativo", 62.0, 165.0, "Emagrecimento", "Foco em funcional e cardio."),
            (3, "Pedro Augusto Lima", "108.641.969-38", "1995-11-03", "(11) 98333-4403", "pedro.lima@email.com", 3, 1, (hoje - timedelta(days=120)).isoformat(), "Ativo", 86.2, 181.0, "Força / Performance", "Sem restrições médicas."),
            (4, "Ana Beatriz Rocha", "109.876.536-28", "2002-02-19", "(11) 98444-5504", "ana.rocha@email.com", 1, 4, (hoje - timedelta(days=90)).isoformat(), "Ativo", 58.4, 163.0, "Condicionamento", "Aulas de mobilidade às terças."),
            (5, "Thiago Mendes Pereira", "111.111.103-01", "1997-06-11", "(11) 98555-6605", "thiago.pereira@email.com", 4, 3, (hoje - timedelta(days=150)).isoformat(), "Ativo", 82.0, 178.0, "Hipertrofia", "Cross training 3x/semana."),
            (6, "Larissa Martins Costa", "112.345.670-40", "2000-09-28", "(11) 98666-7706", "larissa.costa@email.com", 2, 2, (hoje - timedelta(days=75)).isoformat(), "Ativo", 64.5, 168.0, "Saúde e Bem-Estar", "Prefere treinos pela tarde."),
            (7, "Bruno Carvalho Dias", "113.580.237-86", "1994-12-07", "(11) 98777-8807", "bruno.dias@email.com", 1, 1, (hoje - timedelta(days=60)).isoformat(), "Ativo", 91.0, 179.0, "Emagrecimento", "Acompanhamento nutricional externo."),
            (8, "Fernanda Ribeiro Gomes", "114.814.804-30", "1998-03-30", "(11) 98888-9908", "fernanda.gomes@email.com", 3, 4, (hoje - timedelta(days=110)).isoformat(), "Ativo", 60.2, 166.0, "Hipertrofia", "Lesão prévia leve no ombro esquerdo."),
            (9, "Matheus Cardoso Nunes", "116.049.371-57", "2003-05-14", "(11) 98999-1009", "matheus.nunes@email.com", 1, 3, (hoje - timedelta(days=45)).isoformat(), "Suspenso", 73.0, 175.0, "Condicionamento", "Aguardando regularização de mensalidade."),
            (10, "Beatriz Duarte Alves", "117.283.938-76", "1996-07-09", "(11) 98000-1110", "beatriz.alves@email.com", 4, 2, (hoje - timedelta(days=160)).isoformat(), "Ativo", 56.8, 160.0, "Saúde e Bem-Estar", "Frequência regular pela manhã."),
            (11, "Rodrigo Barbosa Teixeira", "118.518.505-46", "1992-01-25", "(11) 98112-2211", "rodrigo.teixeira@email.com", 2, 1, (hoje - timedelta(days=85)).isoformat(), "Inativo", 88.0, 182.0, "Emagrecimento", "Trancou matrícula temporariamente."),
            (12, "Isabela Monteiro Lopes", "119.753.072-08", "2001-10-17", "(11) 98223-3312", "isabela.lopes@email.com", 3, 3, (hoje - timedelta(days=35)).isoformat(), "Ativo", 61.5, 167.0, "Hipertrofia", "Treino focado em membros inferiores."),
        ]
        conn.executemany(
            """
            INSERT INTO alunos (
                id, nome, cpf, data_nascimento, telefone, email, plano_id, instrutor_id,
                data_matricula, status, peso_kg, altura_cm, objetivo, observacoes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            alunos_seed,
        )

        pag_seed = [
            (1, 1, 4, comp_mes(3), 84.90, (hoje - timedelta(days=95)).isoformat(), (hoje - timedelta(days=96)).isoformat(), "Cartão de Crédito", "Pago", "Mensalidade quitada"),
            (2, 2, 2, comp_mes(3), 104.90, (hoje - timedelta(days=94)).isoformat(), (hoje - timedelta(days=94)).isoformat(), "PIX", "Pago", "Pagamento via QR Code"),
            (3, 3, 3, comp_mes(3), 94.90, (hoje - timedelta(days=92)).isoformat(), (hoje - timedelta(days=91)).isoformat(), "Cartão de Débito", "Pago", ""),
            (4, 5, 4, comp_mes(3), 84.90, (hoje - timedelta(days=90)).isoformat(), (hoje - timedelta(days=90)).isoformat(), "PIX", "Pago", ""),
            (5, 1, 4, comp_mes(2), 84.90, (hoje - timedelta(days=65)).isoformat(), (hoje - timedelta(days=65)).isoformat(), "Cartão de Crédito", "Pago", ""),
            (6, 2, 2, comp_mes(2), 104.90, (hoje - timedelta(days=64)).isoformat(), (hoje - timedelta(days=63)).isoformat(), "PIX", "Pago", ""),
            (7, 3, 3, comp_mes(2), 94.90, (hoje - timedelta(days=62)).isoformat(), (hoje - timedelta(days=62)).isoformat(), "PIX", "Pago", ""),
            (8, 4, 1, comp_mes(2), 119.90, (hoje - timedelta(days=61)).isoformat(), (hoje - timedelta(days=60)).isoformat(), "Dinheiro", "Pago", ""),
            (9, 7, 1, comp_mes(2), 119.90, (hoje - timedelta(days=60)).isoformat(), (hoje - timedelta(days=59)).isoformat(), "PIX", "Pago", ""),
            (10, 1, 4, comp_mes(1), 84.90, (hoje - timedelta(days=35)).isoformat(), (hoje - timedelta(days=36)).isoformat(), "Cartão de Crédito", "Pago", ""),
            (11, 2, 2, comp_mes(1), 104.90, (hoje - timedelta(days=34)).isoformat(), (hoje - timedelta(days=34)).isoformat(), "PIX", "Pago", ""),
            (12, 5, 4, comp_mes(1), 84.90, (hoje - timedelta(days=32)).isoformat(), (hoje - timedelta(days=31)).isoformat(), "PIX", "Pago", ""),
            (13, 6, 2, comp_mes(1), 104.90, (hoje - timedelta(days=31)).isoformat(), (hoje - timedelta(days=30)).isoformat(), "Cartão de Débito", "Pago", ""),
            (14, 8, 3, comp_mes(1), 94.90, (hoje - timedelta(days=30)).isoformat(), (hoje - timedelta(days=29)).isoformat(), "PIX", "Pago", ""),
            (15, 9, 1, comp_mes(1), 119.90, (hoje - timedelta(days=28)).isoformat(), None, "Boleto", "Atrasado", "Cobrança enviada via WhatsApp"),
            (16, 1, 4, comp_mes(0), 84.90, (hoje - timedelta(days=5)).isoformat(), (hoje - timedelta(days=6)).isoformat(), "Cartão de Crédito", "Pago", "Recorrência mensal"),
            (17, 2, 2, comp_mes(0), 104.90, (hoje - timedelta(days=4)).isoformat(), (hoje - timedelta(days=4)).isoformat(), "PIX", "Pago", ""),
            (18, 3, 3, comp_mes(0), 94.90, (hoje - timedelta(days=3)).isoformat(), (hoje - timedelta(days=3)).isoformat(), "PIX", "Pago", ""),
            (19, 4, 1, comp_mes(0), 119.90, (hoje + timedelta(days=5)).isoformat(), None, "PIX", "Pendente", "Vence em 5 dias"),
            (20, 5, 4, comp_mes(0), 84.90, (hoje - timedelta(days=2)).isoformat(), (hoje - timedelta(days=2)).isoformat(), "Cartão de Débito", "Pago", ""),
            (21, 6, 2, comp_mes(0), 104.90, (hoje + timedelta(days=7)).isoformat(), None, "Boleto", "Pendente", ""),
            (22, 7, 1, comp_mes(0), 119.90, (hoje - timedelta(days=7)).isoformat(), None, "PIX", "Atrasado", "Aguardando retorno do aluno"),
            (23, 10, 4, comp_mes(0), 84.90, (hoje - timedelta(days=1)).isoformat(), (hoje - timedelta(days=1)).isoformat(), "PIX", "Pago", ""),
            (24, 12, 3, comp_mes(0), 94.90, (hoje - timedelta(days=1)).isoformat(), (hoje - timedelta(days=1)).isoformat(), "Cartão de Crédito", "Pago", ""),
        ]
        conn.executemany(
            """
            INSERT INTO pagamentos (
                id, aluno_id, plano_id, competencia, valor, data_vencimento,
                data_pagamento, forma_pagamento, status, observacoes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            pag_seed,
        )

        treinos_seed = [
            (1, 1, 1, "Hipertrofia Clássica ABC", "Hipertrofia", "ABC", "Seg / Qua / Sex", "Treino A (Peito/Tríceps): Supino Reto 4x10, Crucifixo Inclinado 3x12, Tríceps Pulley 4x12.\nTreino B (Costas/Bíceps): Puxada Frontal 4x10, Remada Curvada 4x10, Rosca Direta 3x12.\nTreino C (Pernas/Ombros): Agachamento Livre 4x8, Leg Press 45 4x12, Desenvolvimento 4x10.", 1),
            (2, 2, 2, "Circuito Metabólico Funcional", "Emagrecimento", "Funcional / Cardio", "Ter / Qui / Sáb", "1. Kettlebell Swing 4x15\n2. Agachamento com Salto 4x12\n3. Corda Naval 4x30s\n4. Prancha Isométrica 4x45s\n5. Esteira HIIT 15min.", 1),
            (3, 3, 1, "Força Máxima ABCD", "Força / Performance", "ABCD", "Seg / Ter / Qui / Sex", "A: Supino 5x5 + Desenvolvimento 4x6.\nB: Levantamento Terra 5x5 + Barra Fixa 4x8.\nC: Agachamento 5x5 + Stiff 4x8.\nD: Acessórios Core e Braços 3x12.", 1),
            (4, 4, 4, "Mobilidade e Base Full Body", "Condicionamento", "Full Body", "Seg / Qua / Sex", "1. Alongamento Dinâmico 10min\n2. Agachamento Taça 3x12\n3. Remada Baixa 3x12\n4. Flexão Inclinada 3x10\n5. Ponte de Glúteo 3x15.", 1),
            (5, 5, 3, "WOD & Hipertrofia Cross", "Hipertrofia", "ABC", "Seg / Qua / Sex / Sáb", "Bloco Força: Clean & Jerk técnico 4x5 + Thruster 4x10.\nWOD: AMRAP 12min (10 Burpees, 15 Box Jumps, 20 Wall Balls).", 1),
            (6, 12, 3, "Ênfase Inferiores AB", "Hipertrofia", "AB", "Seg / Ter / Qui / Sex", "Treino A (Inferiores): Agachamento Búlgaro 4x10, Elevação Pélvica 4x12, Cadeira Extensora 4x15.\nTreino B (Superiores): Puxada Neutra 4x12, Desenvolvimento Halteres 3x12, Abdominal Infra 4x15.", 1),
        ]
        conn.executemany(
            """
            INSERT INTO treinos (
                id, aluno_id, instrutor_id, nome_ficha, objetivo, divisao,
                dias_semana, exercicios, ativo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            treinos_seed,
        )

        freq_seed = [
            (1, 1, (agora - timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"), "Check-in matinal"),
            (2, 2, (agora - timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"), "Aula funcional"),
            (3, 3, (agora - timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"), "Treino de força"),
            (4, 5, (agora - timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"), "Cross Training"),
            (5, 1, (agora - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"), "Musculação"),
            (6, 4, (agora - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"), "Mobilidade + Full Body"),
            (7, 6, (agora - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"), "Treino tarde"),
            (8, 8, (agora - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"), "Superiores"),
            (9, 10, (agora - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"), "Check-in matinal"),
            (10, 2, (agora - timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S"), "Funcional"),
            (11, 3, (agora - timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S"), "Musculação"),
            (12, 7, (agora - timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S"), "Cardio 40min"),
            (13, 12, (agora - timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S"), "Treino A"),
            (14, 1, (agora - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"), "Treino C"),
            (15, 5, (agora - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"), "WOD"),
            (16, 6, (agora - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"), "Musculação"),
            (17, 10, (agora - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"), "Check-in matinal"),
            (18, 12, (agora - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"), "Treino B"),
            (19, 2, (agora - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"), "Funcional"),
            (20, 4, (agora - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"), "Full Body"),
            (21, 8, (agora - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"), "Inferiores"),
            (22, 1, (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), "Treino A"),
            (23, 3, (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), "Treino B"),
            (24, 5, (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), "Cross Training"),
            (25, 10, (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), "Check-in matinal"),
            (26, 12, (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), "Treino A"),
            (27, 1, agora.strftime("%Y-%m-%d %H:%M:%S"), "Treino em andamento"),
            (28, 2, agora.strftime("%Y-%m-%d %H:%M:%S"), "Check-in recepção"),
            (29, 6, agora.strftime("%Y-%m-%d %H:%M:%S"), "Check-in recepção"),
        ]
        conn.executemany(
            "INSERT INTO frequencia (id, aluno_id, data_hora, observacao) VALUES (?, ?, ?, ?)",
            freq_seed,
        )
        self.logger.log_info(
            "Banco local embutido SQLite inicializado com dados de demonstração.",
            context="DatabaseManager._seed_sqlite_data",
        )

    @staticmethod
    def _split_sql_statements(raw_sql: str, db_name: str) -> list[str]:
        """Remove comentários '--' e divide o script SQL em comandos executáveis."""
        clean_lines = []
        for line in raw_sql.splitlines():
            stripped = line.strip()
            if stripped.startswith("--") or not stripped:
                continue
            clean_lines.append(line)
        joined = "\n".join(clean_lines).replace("academia_db", db_name)
        return [stmt.strip() for stmt in joined.split(";") if stmt.strip()]

    # =========================================================================
    # Autenticação e CRUD de Usuários
    # =========================================================================

    def authenticate_user(self, username: str, password: str) -> Optional[Usuario]:
        """Autentica usuário ativo pelo username e hash da senha."""
        user_clean = (username or "").strip()
        if not user_clean or not password:
            return None
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT id, username, senha_hash, nome_completo, perfil, ativo, criado_em
                FROM usuarios
                WHERE username = %s
                LIMIT 1
                """,
                (user_clean,),
            )
            row = cursor.fetchone()

        if not row or not row["ativo"]:
            self.logger.log_warning(
                f"Tentativa de login inválida ou inativa para usuário '{user_clean}'.",
                context="Auth",
            )
            return None

        if not verify_password(password, row["senha_hash"]):
            self.logger.log_warning(
                f"Senha incorreta informada para usuário '{user_clean}'.",
                context="Auth",
            )
            return None

        self.logger.log_info(
            f"Login realizado com sucesso por '{user_clean}' ({row['perfil']}) via {self._active_backend}.",
            context="Auth",
        )
        return Usuario(
            id=int(row["id"]),
            username=row["username"],
            nome_completo=row["nome_completo"],
            perfil=row["perfil"],
            ativo=bool(row["ativo"]),
            criado_em=_to_datetime(row["criado_em"]),
        )

    def list_usuarios(self) -> list[Usuario]:
        """Lista todos os usuários cadastrados no sistema."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT id, username, nome_completo, perfil, ativo, criado_em
                FROM usuarios
                ORDER BY nome_completo ASC
                """
            )
            rows = cursor.fetchall()
        return [
            Usuario(
                id=int(r["id"]),
                username=r["username"],
                nome_completo=r["nome_completo"],
                perfil=r["perfil"],
                ativo=bool(r["ativo"]),
                criado_em=_to_datetime(r["criado_em"]),
            )
            for r in rows
        ]

    def create_usuario(self, usuario: Usuario, password: str) -> int:
        """Cria um novo usuário do sistema com senha com salt PBKDF2."""
        senha_hash = hash_password(password)
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO usuarios (username, senha_hash, nome_completo, perfil, ativo)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    usuario.username.strip(),
                    senha_hash,
                    usuario.nome_completo.strip(),
                    usuario.perfil,
                    1 if usuario.ativo else 0,
                ),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(f"Usuário '{usuario.username}' criado (ID {new_id}).", context="Usuarios")
        return new_id

    def update_usuario(self, usuario: Usuario, new_password: str = "") -> None:
        """Atualiza dados de um usuário (e opcionalmente redefine a senha)."""
        if not usuario.id:
            raise DatabaseError("ID do usuário é obrigatório para atualização.")
        with self._cursor() as cursor:
            if new_password.strip():
                senha_hash = hash_password(new_password.strip())
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET username = %s, nome_completo = %s, perfil = %s, ativo = %s, senha_hash = %s
                    WHERE id = %s
                    """,
                    (
                        usuario.username.strip(),
                        usuario.nome_completo.strip(),
                        usuario.perfil,
                        1 if usuario.ativo else 0,
                        senha_hash,
                        usuario.id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET username = %s, nome_completo = %s, perfil = %s, ativo = %s
                    WHERE id = %s
                    """,
                    (
                        usuario.username.strip(),
                        usuario.nome_completo.strip(),
                        usuario.perfil,
                        1 if usuario.ativo else 0,
                        usuario.id,
                    ),
                )
        self.logger.log_info(f"Usuário ID {usuario.id} atualizado.", context="Usuarios")

    def delete_usuario(self, usuario_id: int) -> None:
        """Remove um usuário pelo ID, impedindo exclusão se for o único administrador ativo."""
        with self._cursor() as cursor:
            cursor.execute("SELECT perfil FROM usuarios WHERE id = %s", (usuario_id,))
            row = cursor.fetchone()
            if not row:
                raise DatabaseError("Usuário não encontrado.")
            if row["perfil"] == "admin":
                cursor.execute("SELECT COUNT(*) AS total FROM usuarios WHERE perfil = 'admin' AND ativo = 1")
                admins = cursor.fetchone()["total"]
                if admins <= 1:
                    raise DatabaseError("Não é possível excluir o único administrador ativo do sistema.")
            cursor.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
        self.logger.log_info(f"Usuário ID {usuario_id} excluído.", context="Usuarios")

    # =========================================================================
    # CRUD de Planos
    # =========================================================================

    def list_planos(self, apenas_ativos: bool = False, busca: str = "") -> list[Plano]:
        """Lista planos de academia com filtro opcional."""
        query = "SELECT id, nome, duracao_dias, valor_mensal, descricao, ativo FROM planos WHERE 1=1"
        params: list[Any] = []
        if apenas_ativos:
            query += " AND ativo = 1"
        if busca.strip():
            query += " AND (nome LIKE %s OR descricao LIKE %s)"
            termo = f"%{busca.strip()}%"
            params.extend([termo, termo])
        query += " ORDER BY valor_mensal ASC, nome ASC"
        with self._cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
        return [
            Plano(
                id=int(r["id"]),
                nome=r["nome"],
                duracao_dias=int(r["duracao_dias"]),
                valor_mensal=float(r["valor_mensal"]),
                descricao=r["descricao"] or "",
                ativo=bool(r["ativo"]),
            )
            for r in rows
        ]

    def create_plano(self, plano: Plano) -> int:
        """Cadastra um novo plano."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO planos (nome, duracao_dias, valor_mensal, descricao, ativo)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    plano.nome.strip(),
                    int(plano.duracao_dias),
                    float(plano.valor_mensal),
                    plano.descricao.strip(),
                    1 if plano.ativo else 0,
                ),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(f"Plano '{plano.nome}' cadastrado (ID {new_id}).", context="Planos")
        return new_id

    def update_plano(self, plano: Plano) -> None:
        """Atualiza um plano existente."""
        if not plano.id:
            raise DatabaseError("ID do plano é obrigatório para atualização.")
        with self._cursor() as cursor:
            cursor.execute(
                """
                UPDATE planos
                SET nome = %s, duracao_dias = %s, valor_mensal = %s, descricao = %s, ativo = %s
                WHERE id = %s
                """,
                (
                    plano.nome.strip(),
                    int(plano.duracao_dias),
                    float(plano.valor_mensal),
                    plano.descricao.strip(),
                    1 if plano.ativo else 0,
                    plano.id,
                ),
            )
        self.logger.log_info(f"Plano ID {plano.id} atualizado.", context="Planos")

    def count_alunos_no_plano(self, plano_id: int) -> int:
        """Conta quantos alunos estão vinculados ao plano informado."""
        with self._cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM alunos WHERE plano_id = %s", (plano_id,))
            return int(cursor.fetchone()["total"])

    def delete_plano(self, plano_id: int) -> None:
        """Exclui um plano pelo ID."""
        with self._cursor() as cursor:
            cursor.execute("DELETE FROM planos WHERE id = %s", (plano_id,))
        self.logger.log_info(f"Plano ID {plano_id} excluído.", context="Planos")

    # =========================================================================
    # CRUD de Instrutores
    # =========================================================================

    def list_instrutores(self, apenas_ativos: bool = False, busca: str = "") -> list[Instrutor]:
        """Lista instrutores cadastrados."""
        query = (
            "SELECT id, nome, cpf, especialidade, cref, telefone, email, turno, ativo "
            "FROM instrutores WHERE 1=1"
        )
        params: list[Any] = []
        if apenas_ativos:
            query += " AND ativo = 1"
        if busca.strip():
            query += " AND (nome LIKE %s OR cpf LIKE %s OR especialidade LIKE %s)"
            termo = f"%{busca.strip()}%"
            params.extend([termo, termo, termo])
        query += " ORDER BY nome ASC"
        with self._cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
        return [
            Instrutor(
                id=int(r["id"]),
                nome=r["nome"],
                cpf=r["cpf"],
                especialidade=r["especialidade"],
                cref=r["cref"] or "",
                telefone=r["telefone"] or "",
                email=r["email"] or "",
                turno=r["turno"] or "Integral",
                ativo=bool(r["ativo"]),
            )
            for r in rows
        ]

    def create_instrutor(self, instrutor: Instrutor) -> int:
        """Cadastra um novo instrutor."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO instrutores (nome, cpf, especialidade, cref, telefone, email, turno, ativo)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    instrutor.nome.strip(),
                    instrutor.cpf.strip(),
                    instrutor.especialidade.strip(),
                    instrutor.cref.strip(),
                    instrutor.telefone.strip(),
                    instrutor.email.strip(),
                    instrutor.turno.strip(),
                    1 if instrutor.ativo else 0,
                ),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(f"Instrutor '{instrutor.nome}' cadastrado (ID {new_id}).", context="Instrutores")
        return new_id

    def update_instrutor(self, instrutor: Instrutor) -> None:
        """Atualiza dados de um instrutor."""
        if not instrutor.id:
            raise DatabaseError("ID do instrutor é obrigatório para atualização.")
        with self._cursor() as cursor:
            cursor.execute(
                """
                UPDATE instrutores
                SET nome = %s, cpf = %s, especialidade = %s, cref = %s,
                    telefone = %s, email = %s, turno = %s, ativo = %s
                WHERE id = %s
                """,
                (
                    instrutor.nome.strip(),
                    instrutor.cpf.strip(),
                    instrutor.especialidade.strip(),
                    instrutor.cref.strip(),
                    instrutor.telefone.strip(),
                    instrutor.email.strip(),
                    instrutor.turno.strip(),
                    1 if instrutor.ativo else 0,
                    instrutor.id,
                ),
            )
        self.logger.log_info(f"Instrutor ID {instrutor.id} atualizado.", context="Instrutores")

    def delete_instrutor(self, instrutor_id: int) -> None:
        """Exclui um instrutor pelo ID."""
        with self._cursor() as cursor:
            cursor.execute("DELETE FROM instrutores WHERE id = %s", (instrutor_id,))
        self.logger.log_info(f"Instrutor ID {instrutor_id} excluído.", context="Instrutores")

    # =========================================================================
    # CRUD de Alunos
    # =========================================================================

    def list_alunos(
        self,
        busca: str = "",
        status: str = "Todos",
        plano_id: Optional[int] = None,
    ) -> list[Aluno]:
        """Lista alunos com dados de plano e instrutor associados."""
        query = """
            SELECT
                a.id, a.nome, a.cpf, a.data_nascimento, a.telefone, a.email,
                a.plano_id, COALESCE(p.nome, 'Sem Plano') AS plano_nome,
                a.instrutor_id, COALESCE(i.nome, 'Sem Instrutor') AS instrutor_nome,
                a.data_matricula, a.status, a.peso_kg, a.altura_cm, a.objetivo, a.observacoes
            FROM alunos a
            LEFT JOIN planos p ON p.id = a.plano_id
            LEFT JOIN instrutores i ON i.id = a.instrutor_id
            WHERE 1=1
        """
        params: list[Any] = []
        if busca.strip():
            query += " AND (a.nome LIKE %s OR a.cpf LIKE %s OR a.email LIKE %s)"
            termo = f"%{busca.strip()}%"
            params.extend([termo, termo, termo])
        if status and status != "Todos":
            query += " AND a.status = %s"
            params.append(status)
        if plano_id is not None:
            query += " AND a.plano_id = %s"
            params.append(plano_id)
        query += " ORDER BY a.nome ASC"

        with self._cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        return [
            Aluno(
                id=int(r["id"]),
                nome=r["nome"],
                cpf=r["cpf"],
                data_nascimento=_to_date(r["data_nascimento"]),
                telefone=r["telefone"] or "",
                email=r["email"] or "",
                plano_id=int(r["plano_id"]) if r["plano_id"] is not None else None,
                plano_nome=r["plano_nome"],
                instrutor_id=int(r["instrutor_id"]) if r["instrutor_id"] is not None else None,
                instrutor_nome=r["instrutor_nome"],
                data_matricula=_to_date(r["data_matricula"]),
                status=r["status"],
                peso_kg=float(r["peso_kg"]) if r["peso_kg"] is not None else None,
                altura_cm=float(r["altura_cm"]) if r["altura_cm"] is not None else None,
                objetivo=r["objetivo"] or "Hipertrofia",
                observacoes=r["observacoes"] or "",
            )
            for r in rows
        ]

    def create_aluno(self, aluno: Aluno) -> int:
        """Cadastra um novo aluno no banco."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO alunos (
                    nome, cpf, data_nascimento, telefone, email, plano_id, instrutor_id,
                    data_matricula, status, peso_kg, altura_cm, objetivo, observacoes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    aluno.nome.strip(),
                    aluno.cpf.strip(),
                    aluno.data_nascimento,
                    aluno.telefone.strip(),
                    aluno.email.strip(),
                    aluno.plano_id,
                    aluno.instrutor_id,
                    aluno.data_matricula or date.today(),
                    aluno.status,
                    aluno.peso_kg,
                    aluno.altura_cm,
                    aluno.objetivo,
                    aluno.observacoes.strip(),
                ),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(f"Aluno '{aluno.nome}' matriculado (ID {new_id}).", context="Alunos")
        return new_id

    def update_aluno(self, aluno: Aluno) -> None:
        """Atualiza os dados cadastrais de um aluno."""
        if not aluno.id:
            raise DatabaseError("ID do aluno é obrigatório para atualização.")
        with self._cursor() as cursor:
            cursor.execute(
                """
                UPDATE alunos
                SET nome = %s, cpf = %s, data_nascimento = %s, telefone = %s, email = %s,
                    plano_id = %s, instrutor_id = %s, data_matricula = %s, status = %s,
                    peso_kg = %s, altura_cm = %s, objetivo = %s, observacoes = %s
                WHERE id = %s
                """,
                (
                    aluno.nome.strip(),
                    aluno.cpf.strip(),
                    aluno.data_nascimento,
                    aluno.telefone.strip(),
                    aluno.email.strip(),
                    aluno.plano_id,
                    aluno.instrutor_id,
                    aluno.data_matricula or date.today(),
                    aluno.status,
                    aluno.peso_kg,
                    aluno.altura_cm,
                    aluno.objetivo,
                    aluno.observacoes.strip(),
                    aluno.id,
                ),
            )
        self.logger.log_info(f"Aluno ID {aluno.id} atualizado.", context="Alunos")

    def delete_aluno(self, aluno_id: int) -> None:
        """Exclui um aluno e seus vínculos em cascata."""
        with self._cursor() as cursor:
            cursor.execute("DELETE FROM alunos WHERE id = %s", (aluno_id,))
        self.logger.log_info(f"Aluno ID {aluno_id} excluído.", context="Alunos")

    # =========================================================================
    # CRUD de Pagamentos / Mensalidades
    # =========================================================================

    def list_pagamentos(
        self,
        busca: str = "",
        status: str = "Todos",
        competencia: str = "",
    ) -> list[Pagamento]:
        """Lista pagamentos filtrados por aluno, status ou competência (YYYY-MM)."""
        query = """
            SELECT
                pg.id, pg.aluno_id, a.nome AS aluno_nome,
                pg.plano_id, COALESCE(p.nome, 'Avulso') AS plano_nome,
                pg.competencia, pg.valor, pg.data_vencimento, pg.data_pagamento,
                pg.forma_pagamento, pg.status, pg.observacoes
            FROM pagamentos pg
            INNER JOIN alunos a ON a.id = pg.aluno_id
            LEFT JOIN planos p ON p.id = pg.plano_id
            WHERE 1=1
        """
        params: list[Any] = []
        if busca.strip():
            query += " AND (a.nome LIKE %s OR pg.competencia LIKE %s OR pg.forma_pagamento LIKE %s)"
            termo = f"%{busca.strip()}%"
            params.extend([termo, termo, termo])
        if status and status != "Todos":
            query += " AND pg.status = %s"
            params.append(status)
        if competencia.strip():
            query += " AND pg.competencia = %s"
            params.append(competencia.strip())
        query += " ORDER BY pg.data_vencimento DESC, pg.id DESC"

        with self._cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        return [
            Pagamento(
                id=int(r["id"]),
                aluno_id=int(r["aluno_id"]),
                aluno_nome=r["aluno_nome"],
                plano_id=int(r["plano_id"]) if r["plano_id"] is not None else None,
                plano_nome=r["plano_nome"],
                competencia=r["competencia"],
                valor=float(r["valor"]),
                data_vencimento=_to_date(r["data_vencimento"]),
                data_pagamento=_to_date(r["data_pagamento"]),
                forma_pagamento=r["forma_pagamento"],
                status=r["status"],
                observacoes=r["observacoes"] or "",
            )
            for r in rows
        ]

    def create_pagamento(self, pagamento: Pagamento) -> int:
        """Lança uma nova mensalidade/pagamento."""
        data_pag = pagamento.data_pagamento
        if pagamento.status == "Pago" and data_pag is None:
            data_pag = date.today()
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO pagamentos (
                    aluno_id, plano_id, competencia, valor, data_vencimento,
                    data_pagamento, forma_pagamento, status, observacoes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    pagamento.aluno_id,
                    pagamento.plano_id,
                    pagamento.competencia.strip(),
                    float(pagamento.valor),
                    pagamento.data_vencimento or date.today(),
                    data_pag,
                    pagamento.forma_pagamento,
                    pagamento.status,
                    pagamento.observacoes.strip(),
                ),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(
            f"Mensalidade lançada (ID {new_id}) para aluno ID {pagamento.aluno_id}.",
            context="Pagamentos",
        )
        return new_id

    def update_pagamento(self, pagamento: Pagamento) -> None:
        """Atualiza uma mensalidade existente."""
        if not pagamento.id:
            raise DatabaseError("ID do pagamento é obrigatório para atualização.")
        data_pag = pagamento.data_pagamento
        if pagamento.status == "Pago" and data_pag is None:
            data_pag = date.today()
        elif pagamento.status != "Pago":
            data_pag = None
        with self._cursor() as cursor:
            cursor.execute(
                """
                UPDATE pagamentos
                SET aluno_id = %s, plano_id = %s, competencia = %s, valor = %s,
                    data_vencimento = %s, data_pagamento = %s, forma_pagamento = %s,
                    status = %s, observacoes = %s
                WHERE id = %s
                """,
                (
                    pagamento.aluno_id,
                    pagamento.plano_id,
                    pagamento.competencia.strip(),
                    float(pagamento.valor),
                    pagamento.data_vencimento or date.today(),
                    data_pag,
                    pagamento.forma_pagamento,
                    pagamento.status,
                    pagamento.observacoes.strip(),
                    pagamento.id,
                ),
            )
        self.logger.log_info(f"Pagamento ID {pagamento.id} atualizado.", context="Pagamentos")

    def marcar_pagamento_pago(
        self,
        pagamento_id: int,
        forma_pagamento: str = "PIX",
        data_pagamento: Optional[date] = None,
    ) -> None:
        """Dá baixa rápida em uma mensalidade pendente ou atrasada."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                UPDATE pagamentos
                SET status = 'Pago', forma_pagamento = %s, data_pagamento = %s
                WHERE id = %s
                """,
                (forma_pagamento, data_pagamento or date.today(), pagamento_id),
            )
        self.logger.log_info(f"Baixa realizada no pagamento ID {pagamento_id}.", context="Pagamentos")

    def delete_pagamento(self, pagamento_id: int) -> None:
        """Exclui um registro de pagamento."""
        with self._cursor() as cursor:
            cursor.execute("DELETE FROM pagamentos WHERE id = %s", (pagamento_id,))
        self.logger.log_info(f"Pagamento ID {pagamento_id} excluído.", context="Pagamentos")

    def gerar_mensalidades_mes(self, competencia: str) -> int:
        """Gera mensalidades pendentes para alunos ativos ainda sem cobrança na competência."""
        if not re.match(r"^\d{4}-\d{2}$", competencia.strip()):
            raise DatabaseError("Competência inválida. Use o formato AAAA-MM (ex: 2026-12).")
        ano, mes = map(int, competencia.split("-"))
        vencimento = date(ano, mes, 10)
        gerados = 0
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT a.id AS aluno_id, a.plano_id, p.valor_mensal
                FROM alunos a
                INNER JOIN planos p ON p.id = a.plano_id
                WHERE a.status = 'Ativo'
                  AND NOT EXISTS (
                      SELECT 1 FROM pagamentos pg
                      WHERE pg.aluno_id = a.id AND pg.competencia = %s
                  )
                """,
                (competencia,),
            )
            pendentes = cursor.fetchall()
            for row in pendentes:
                cursor.execute(
                    """
                    INSERT INTO pagamentos (
                        aluno_id, plano_id, competencia, valor, data_vencimento,
                        data_pagamento, forma_pagamento, status, observacoes
                    )
                    VALUES (%s, %s, %s, %s, %s, NULL, 'PIX', 'Pendente', 'Gerado em lote')
                    """,
                    (row["aluno_id"], row["plano_id"], competencia, row["valor_mensal"], vencimento),
                )
                gerados += 1
        self.logger.log_info(
            f"Geração em lote para {competencia}: {gerados} mensalidade(s) criada(s).",
            context="Pagamentos",
        )
        return gerados

    # =========================================================================
    # CRUD de Fichas de Treino
    # =========================================================================

    def list_treinos(
        self,
        busca: str = "",
        aluno_id: Optional[int] = None,
        apenas_ativos: bool = False,
    ) -> list[Treino]:
        """Lista fichas de treino prescritas."""
        query = """
            SELECT
                t.id, t.aluno_id, a.nome AS aluno_nome,
                t.instrutor_id, COALESCE(i.nome, 'Sem Instrutor') AS instrutor_nome,
                t.nome_ficha, t.objetivo, t.divisao, t.dias_semana, t.exercicios,
                t.ativo, t.criado_em
            FROM treinos t
            INNER JOIN alunos a ON a.id = t.aluno_id
            LEFT JOIN instrutores i ON i.id = t.instrutor_id
            WHERE 1=1
        """
        params: list[Any] = []
        if busca.strip():
            query += " AND (a.nome LIKE %s OR t.nome_ficha LIKE %s OR t.objetivo LIKE %s)"
            termo = f"%{busca.strip()}%"
            params.extend([termo, termo, termo])
        if aluno_id is not None:
            query += " AND t.aluno_id = %s"
            params.append(aluno_id)
        if apenas_ativos:
            query += " AND t.ativo = 1"
        query += " ORDER BY t.criado_em DESC, t.id DESC"

        with self._cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        return [
            Treino(
                id=int(r["id"]),
                aluno_id=int(r["aluno_id"]),
                aluno_nome=r["aluno_nome"],
                instrutor_id=int(r["instrutor_id"]) if r["instrutor_id"] is not None else None,
                instrutor_nome=r["instrutor_nome"],
                nome_ficha=r["nome_ficha"],
                objetivo=r["objetivo"],
                divisao=r["divisao"],
                dias_semana=r["dias_semana"] or "",
                exercicios=r["exercicios"],
                ativo=bool(r["ativo"]),
                criado_em=_to_datetime(r["criado_em"]),
            )
            for r in rows
        ]

    def create_treino(self, treino: Treino) -> int:
        """Cria uma nova ficha de treino."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO treinos (
                    aluno_id, instrutor_id, nome_ficha, objetivo,
                    divisao, dias_semana, exercicios, ativo
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    treino.aluno_id,
                    treino.instrutor_id,
                    treino.nome_ficha.strip(),
                    treino.objetivo.strip(),
                    treino.divisao.strip(),
                    treino.dias_semana.strip(),
                    treino.exercicios.strip(),
                    1 if treino.ativo else 0,
                ),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(
            f"Ficha '{treino.nome_ficha}' criada para aluno ID {treino.aluno_id}.",
            context="Treinos",
        )
        return new_id

    def update_treino(self, treino: Treino) -> None:
        """Atualiza uma ficha de treino existente."""
        if not treino.id:
            raise DatabaseError("ID da ficha de treino é obrigatório para atualização.")
        with self._cursor() as cursor:
            cursor.execute(
                """
                UPDATE treinos
                SET aluno_id = %s, instrutor_id = %s, nome_ficha = %s, objetivo = %s,
                    divisao = %s, dias_semana = %s, exercicios = %s, ativo = %s
                WHERE id = %s
                """,
                (
                    treino.aluno_id,
                    treino.instrutor_id,
                    treino.nome_ficha.strip(),
                    treino.objetivo.strip(),
                    treino.divisao.strip(),
                    treino.dias_semana.strip(),
                    treino.exercicios.strip(),
                    1 if treino.ativo else 0,
                    treino.id,
                ),
            )
        self.logger.log_info(f"Ficha de treino ID {treino.id} atualizada.", context="Treinos")

    def delete_treino(self, treino_id: int) -> None:
        """Exclui uma ficha de treino."""
        with self._cursor() as cursor:
            cursor.execute("DELETE FROM treinos WHERE id = %s", (treino_id,))
        self.logger.log_info(f"Ficha de treino ID {treino_id} excluída.", context="Treinos")

    # =========================================================================
    # CRUD de Frequência / Check-in
    # =========================================================================

    def list_frequencia(self, busca: str = "", limite: int = 120) -> list[Frequencia]:
        """Lista os check-ins mais recentes de alunos."""
        query = """
            SELECT f.id, f.aluno_id, a.nome AS aluno_nome, f.data_hora, f.observacao
            FROM frequencia f
            INNER JOIN alunos a ON a.id = f.aluno_id
            WHERE 1=1
        """
        params: list[Any] = []
        if busca.strip():
            query += " AND (a.nome LIKE %s OR f.observacao LIKE %s)"
            termo = f"%{busca.strip()}%"
            params.extend([termo, termo])
        query += " ORDER BY f.data_hora DESC, f.id DESC LIMIT %s"
        params.append(int(limite))

        with self._cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        return [
            Frequencia(
                id=int(r["id"]),
                aluno_id=int(r["aluno_id"]),
                aluno_nome=r["aluno_nome"],
                data_hora=_to_datetime(r["data_hora"]),
                observacao=r["observacao"] or "",
            )
            for r in rows
        ]

    def registrar_checkin(self, aluno_id: int, observacao: str = "") -> int:
        """Registra um novo check-in de presença do aluno."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO frequencia (aluno_id, data_hora, observacao)
                VALUES (%s, %s, %s)
                """,
                (aluno_id, datetime.now(), observacao.strip()),
            )
            new_id = int(cursor.lastrowid)
        self.logger.log_info(f"Check-in registrado para aluno ID {aluno_id}.", context="Frequencia")
        return new_id

    def delete_frequencia(self, frequencia_id: int) -> None:
        """Remove um registro de check-in."""
        with self._cursor() as cursor:
            cursor.execute("DELETE FROM frequencia WHERE id = %s", (frequencia_id,))
        self.logger.log_info(f"Registro de frequência ID {frequencia_id} excluído.", context="Frequencia")

    # =========================================================================
    # Consultas Analíticas para Dashboard, Gráficos e Relatórios
    # =========================================================================

    def get_dashboard_kpis(self) -> dict[str, Any]:
        """Retorna indicadores-chave resumidos da academia."""
        hoje = date.today()
        competencia_atual = hoje.strftime("%Y-%m")
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    COUNT(*) AS total_alunos,
                    SUM(CASE WHEN status = 'Ativo' THEN 1 ELSE 0 END) AS alunos_ativos
                FROM alunos
                """
            )
            alunos_row = cursor.fetchone()

            cursor.execute("SELECT COUNT(*) AS total FROM instrutores WHERE ativo = 1")
            instrutores_ativos = int(cursor.fetchone()["total"] or 0)

            cursor.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN status = 'Pago' AND competencia = %s THEN valor ELSE 0 END), 0) AS receita_mes,
                    COALESCE(SUM(CASE WHEN status IN ('Pendente', 'Atrasado') THEN 1 ELSE 0 END), 0) AS pendentes_qtd,
                    COALESCE(SUM(CASE WHEN status IN ('Pendente', 'Atrasado') THEN valor ELSE 0 END), 0) AS pendentes_valor,
                    COALESCE(SUM(CASE WHEN status = 'Atrasado' THEN 1 ELSE 0 END), 0) AS atrasados_qtd
                FROM pagamentos
                """,
                (competencia_atual,),
            )
            pag_row = cursor.fetchone()

            cursor.execute(
                "SELECT COUNT(*) AS total FROM frequencia WHERE DATE(data_hora) = %s",
                (hoje,),
            )
            checkins_hoje = int(cursor.fetchone()["total"] or 0)

            cursor.execute(
                """
                SELECT COALESCE(AVG(p.valor_mensal), 0) AS ticket_medio
                FROM alunos a
                INNER JOIN planos p ON p.id = a.plano_id
                WHERE a.status = 'Ativo'
                """
            )
            ticket_medio = float(cursor.fetchone()["ticket_medio"] or 0.0)

        return {
            "total_alunos": int(alunos_row["total_alunos"] or 0),
            "alunos_ativos": int(alunos_row["alunos_ativos"] or 0),
            "instrutores_ativos": instrutores_ativos,
            "receita_mes": float(pag_row["receita_mes"] or 0.0),
            "pendentes_qtd": int(pag_row["pendentes_qtd"] or 0),
            "pendentes_valor": float(pag_row["pendentes_valor"] or 0.0),
            "atrasados_qtd": int(pag_row["atrasados_qtd"] or 0),
            "checkins_hoje": checkins_hoje,
            "ticket_medio": round(ticket_medio, 2),
        }

    def get_receita_mensal(self, meses: int = 6) -> list[dict[str, Any]]:
        """Retorna receita confirmada vs pendente/atrasada agrupada por mês."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    competencia,
                    COALESCE(SUM(CASE WHEN status = 'Pago' THEN valor ELSE 0 END), 0) AS pago,
                    COALESCE(SUM(CASE WHEN status IN ('Pendente', 'Atrasado') THEN valor ELSE 0 END), 0) AS aberto
                FROM pagamentos
                GROUP BY competencia
                ORDER BY competencia DESC
                LIMIT %s
                """,
                (int(meses),),
            )
            rows = cursor.fetchall()
        rows.reverse()
        return [
            {
                "competencia": r["competencia"],
                "pago": float(r["pago"] or 0.0),
                "aberto": float(r["aberto"] or 0.0),
            }
            for r in rows
        ]

    def get_alunos_por_plano(self) -> list[dict[str, Any]]:
        """Retorna quantidade de alunos ativos por plano."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(p.nome, 'Sem Plano') AS plano, COUNT(a.id) AS total
                FROM planos p
                LEFT JOIN alunos a ON a.plano_id = p.id AND a.status = 'Ativo'
                GROUP BY p.id, p.nome
                HAVING total > 0
                ORDER BY total DESC
                """
            )
            rows = cursor.fetchall()
        return [{"plano": r["plano"], "total": int(r["total"])} for r in rows]

    def get_frequencia_semanal(self, dias: int = 7) -> list[dict[str, Any]]:
        """Retorna a quantidade de check-ins diários nos últimos N dias."""
        hoje = date.today()
        inicio = hoje - timedelta(days=dias - 1)
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT DATE(data_hora) AS dia, COUNT(*) AS total
                FROM frequencia
                WHERE DATE(data_hora) >= %s
                GROUP BY DATE(data_hora)
                ORDER BY dia ASC
                """,
                (inicio,),
            )
            rows = cursor.fetchall()

        mapa: dict[date, int] = {}
        for r in rows:
            d = _to_date(r["dia"])
            if d is not None:
                mapa[d] = int(r["total"])

        resultado = []
        for offset in range(dias):
            d = inicio + timedelta(days=offset)
            resultado.append({"dia": d.strftime("%d/%m"), "total": mapa.get(d, 0)})
        return resultado

    def get_alunos_por_objetivo(self) -> list[dict[str, Any]]:
        """Retorna distribuição de alunos por objetivo de treino."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT objetivo, COUNT(*) AS total
                FROM alunos
                GROUP BY objetivo
                ORDER BY total DESC
                """
            )
            rows = cursor.fetchall()
        return [{"objetivo": r["objetivo"], "total": int(r["total"])} for r in rows]

    def get_status_pagamentos(self) -> list[dict[str, Any]]:
        """Retorna contagem e montante total por status de pagamento."""
        with self._cursor() as cursor:
            cursor.execute(
                """
                SELECT status, COUNT(*) AS total, COALESCE(SUM(valor), 0) AS valor_total
                FROM pagamentos
                GROUP BY status
                ORDER BY CASE status
                    WHEN 'Pago' THEN 1
                    WHEN 'Pendente' THEN 2
                    WHEN 'Atrasado' THEN 3
                    ELSE 4
                END
                """
            )
            rows = cursor.fetchall()
        return [
            {
                "status": r["status"],
                "total": int(r["total"]),
                "valor_total": float(r["valor_total"] or 0.0),
            }
            for r in rows
        ]
