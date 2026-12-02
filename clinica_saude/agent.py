"""Definição da arquitetura multiagente da Clínica Saúde Integrada no Google ADK."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.models.google_llm import Gemini
from google.genai import types

from .prompts import AGENDA_INSTRUCTION, TRIAGEM_INSTRUCTION
from .tools import (
    agendar_consulta,
    cancelar_consulta,
    consultar_agendamento,
    consultar_especialistas,
    listar_especialidades_e_convenios,
    registrar_dados_paciente,
)

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")
load_dotenv()

DEFAULT_MODEL = os.getenv("ADK_MODEL", "gemini-2.5-flash")

_LLM_MODEL = Gemini(
    model=DEFAULT_MODEL,
    retry_options=types.HttpRetryOptions(
        attempts=3,
        initial_delay=1.0,
        max_delay=4.0,
        http_status_codes=[429, 500, 503, 504],
    ),
)

agenda_agent = LlmAgent(
    name="gestao_agenda",
    model=_LLM_MODEL,
    description=(
        "Agente especialista responsável exclusivamente por consultar especialistas e "
        "horários disponíveis, verificar convênios aceitos e agendar, remarcar ou "
        "cancelar consultas médicas."
    ),
    instruction=AGENDA_INSTRUCTION,
    tools=[
        consultar_especialistas,
        agendar_consulta,
        cancelar_consulta,
        consultar_agendamento,
        listar_especialidades_e_convenios,
    ],
)

triagem_agent = LlmAgent(
    name="triagem_recepcao",
    model=_LLM_MODEL,
    description=(
        "Agente orquestrador de recepção e pré-triagem da Clínica Saúde Integrada. "
        "Recebe o paciente, coleta dados iniciais, aplica guardrail de emergência "
        "e encaminha para o agente de agenda quando o paciente deseja marcar, "
        "remarcar ou cancelar consultas."
    ),
    instruction=TRIAGEM_INSTRUCTION,
    tools=[
        registrar_dados_paciente,
        listar_especialidades_e_convenios,
    ],
    sub_agents=[agenda_agent],
)

# Ponto de entrada padrão descoberto pelo `adk web` e pelo Runner.
root_agent = triagem_agent
