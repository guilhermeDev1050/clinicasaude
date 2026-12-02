"""Pacote principal do núcleo multiagente da Clínica Saúde Integrada."""

from . import agent
from .agent import agenda_agent, root_agent, triagem_agent

__all__ = ["agent", "root_agent", "triagem_agent", "agenda_agent"]
