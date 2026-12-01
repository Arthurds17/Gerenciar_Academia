"""Pacote com as telas e componentes visuais do Gerenciador de Academia."""

from views.alunos_view import AlunosView
from views.dashboard_view import DashboardView
from views.instrutores_view import InstrutoresView
from views.pagamentos_view import PagamentosView
from views.planos_view import PlanosView
from views.sistema_view import SistemaView
from views.treinos_view import TreinosView

__all__ = [
    "DashboardView",
    "AlunosView",
    "PlanosView",
    "InstrutoresView",
    "PagamentosView",
    "TreinosView",
    "SistemaView",
]
