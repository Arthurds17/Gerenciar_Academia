"""Configurações globais e persistência de parâmetros do Gerenciador de Academia."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
SQLITE_DB_FILE = BASE_DIR / "academia.db"
LOG_FILE = BASE_DIR / "error.log"
SCHEMA_FILE = BASE_DIR / "schema.sql"
REPORTS_DIR = BASE_DIR / "relatorios"

APP_TITLE = "IronPulse Academy — Gerenciador de Academia"
APP_VERSION = "1.0.0"

# Paleta de cores moderna para Tkinter e gráficos Matplotlib
COLORS = {
    "bg": "#F1F5F9",
    "surface": "#FFFFFF",
    "sidebar": "#1E293B",
    "sidebar_hover": "#334155",
    "sidebar_active": "#10B981",
    "primary": "#10B981",
    "primary_dark": "#059669",
    "secondary": "#3B82F6",
    "secondary_dark": "#2563EB",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "danger_dark": "#DC2626",
    "text": "#0F172A",
    "text_muted": "#64748B",
    "text_light": "#F8FAFC",
    "border": "#CBD5E1",
    "row_alt": "#F8FAFC",
    "badge_paid_bg": "#DCFCE7",
    "badge_paid_fg": "#166534",
    "badge_pending_bg": "#FEF3C7",
    "badge_pending_fg": "#92400E",
    "badge_late_bg": "#FEE2E2",
    "badge_late_fg": "#991B1B",
}

# Constantes de domínio da academia
STATUS_ALUNO = ("Ativo", "Inativo", "Suspenso")
OBJETIVOS_ALUNO = (
    "Hipertrofia",
    "Emagrecimento",
    "Condicionamento",
    "Saúde e Bem-Estar",
    "Força / Performance",
    "Reabilitação",
)
ESPECIALIDADES_INSTRUTOR = (
    "Musculação",
    "Treinamento Funcional",
    "Spinning / Cardio",
    "Cross Training",
    "Pilates / Mobilidade",
    "Lutas / Artes Marciais",
)
TURNOS_INSTRUTOR = ("Manhã", "Tarde", "Noite", "Integral")
FORMAS_PAGAMENTO = ("PIX", "Cartão de Crédito", "Cartão de Débito", "Dinheiro", "Boleto")
STATUS_PAGAMENTO = ("Pago", "Pendente", "Atrasado")
DIVISOES_TREINO = ("Full Body", "AB", "ABC", "ABCD", "ABCDE", "Funcional / Cardio")
PERFIS_USUARIO = ("admin", "recepcao", "instrutor")


@dataclass
class DatabaseConfig:
    """Parâmetros de conexão com o banco (MySQL ou SQLite embutido)."""

    backend: str = "auto"  # "auto", "mysql" ou "sqlite"
    host: str = "localhost"
    port: int = 3306
    user: str = "root"
    password: str = ""
    database: str = "academia_db"
    sqlite_path: str = str(SQLITE_DB_FILE)

    def to_dict(self) -> dict[str, Any]:
        """Retorna os parâmetros como dicionário serializável."""
        return asdict(self)


def load_db_config(config_path: Path = CONFIG_FILE) -> DatabaseConfig:
    """Carrega a configuração do banco do arquivo JSON ou retorna valores padrão."""
    if not config_path.exists():
        return DatabaseConfig()
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        backend = str(raw.get("backend", "auto")).lower()
        if backend not in ("auto", "mysql", "sqlite"):
            backend = "auto"
        return DatabaseConfig(
            backend=backend,
            host=str(raw.get("host", "localhost")),
            port=int(raw.get("port", 3306)),
            user=str(raw.get("user", "root")),
            password=str(raw.get("password", "")),
            database=str(raw.get("database", "academia_db")),
            sqlite_path=str(raw.get("sqlite_path", str(SQLITE_DB_FILE))),
        )
    except (OSError, ValueError, TypeError):
        return DatabaseConfig()


def save_db_config(config: DatabaseConfig, config_path: Path = CONFIG_FILE) -> None:
    """Persiste a configuração do MySQL em arquivo JSON."""
    config_path.write_text(
        json.dumps(config.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
