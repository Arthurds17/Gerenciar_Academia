"""Ponto de entrada principal do Gerenciador de Academia (IronPulse Academy)."""

from __future__ import annotations

from config import load_db_config
from database import DatabaseManager
from gui import AppGUI
from logger import Logger


def main() -> None:
    """Inicializa logger, gerenciador de banco MySQL e interface gráfica Tkinter."""
    logger = Logger.get_instance()
    try:
        db_config = load_db_config()
        db_manager = DatabaseManager(config=db_config, logger=logger)
        app = AppGUI(db=db_manager, logger=logger)
        app.start()
    except Exception as exc:
        logger.log_exception("Falha crítica ao iniciar a aplicação.", exc, context="main")
        raise


if __name__ == "__main__":
    main()
