"""Módulo de registro de logs e erros (error.log) utilizando POO."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from config import LOG_FILE


class Logger:
    """Gerenciador centralizado de logs da aplicação gravando em error.log."""

    _instance: Optional["Logger"] = None

    def __init__(self, log_path: Path | str = LOG_FILE) -> None:
        """Inicializa o logger com handler de arquivo rotativo em UTF-8."""
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        # Garante que o arquivo error.log exista desde a inicialização
        if not self.log_path.exists():
            self.log_path.touch()

        logger_name = f"GerenciadorAcademia.{self.log_path.resolve()}"
        self._logger = logging.getLogger(logger_name)
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False

        if not self._logger.handlers:
            formatter = logging.Formatter(
                fmt="[%(asctime)s] [%(levelname)s] [%(context)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            file_handler = RotatingFileHandler(
                self.log_path,
                maxBytes=1_048_576,  # 1 MB
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(formatter)
            self._logger.addHandler(file_handler)

    @classmethod
    def get_instance(cls, log_path: Path | str = LOG_FILE) -> "Logger":
        """Retorna a instância compartilhada do Logger."""
        if cls._instance is None or Path(log_path) != cls._instance.log_path:
            cls._instance = cls(log_path=log_path)
        return cls._instance

    def log_info(self, message: str, context: str = "Sistema") -> None:
        """Registra evento informativo."""
        self._logger.info(message, extra={"context": context})

    def log_warning(self, message: str, context: str = "Sistema") -> None:
        """Registra aviso operacional."""
        self._logger.warning(message, extra={"context": context})

    def log_error(self, message: str, context: str = "Sistema") -> None:
        """Registra erro sem stack trace."""
        self._logger.error(message, extra={"context": context})

    def log_exception(
        self,
        message: str,
        exc: Optional[BaseException] = None,
        context: str = "Sistema",
    ) -> None:
        """Registra erro detalhado com stack trace completo da exceção."""
        if exc is not None:
            exc_info = (type(exc), exc, exc.__traceback__)
            self._logger.error(
                f"{message} | Detalhes: {exc}",
                exc_info=exc_info,
                extra={"context": context},
            )
        else:
            self._logger.exception(message, extra={"context": context})

    def read_logs(self, max_lines: int = 200) -> str:
        """Lê as últimas linhas registradas no arquivo error.log."""
        if not self.log_path.exists():
            return "Nenhum registro encontrado."
        try:
            lines = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            if not lines:
                return "Arquivo error.log vazio até o momento."
            return "\n".join(lines[-max_lines:])
        except OSError as exc:
            return f"Erro ao ler arquivo de log: {exc}"

    def clear_logs(self) -> None:
        """Limpa o conteúdo do arquivo error.log preservando o cabeçalho de evento."""
        for handler in self._logger.handlers:
            handler.flush()
        self.log_path.write_text("", encoding="utf-8")
        self.log_info("Arquivo de log limpo pelo usuário.", context="Logger")
