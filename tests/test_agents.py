"""Testes estruturais e de configuração dos agentes ADK da Clínica Saúde Integrada."""

from __future__ import annotations

import asyncio
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.cli.utils.agent_loader import AgentLoader
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.utils import instructions_utils

from clinica_saude.agent import agenda_agent, root_agent, triagem_agent
from clinica_saude.prompts import AGENDA_INSTRUCTION, TRIAGEM_INSTRUCTION


def test_arquitetura_nao_monolitica_com_orquestrador_e_subagente():
    assert isinstance(root_agent, LlmAgent)
    assert root_agent is triagem_agent
    assert root_agent.name == "triagem_recepcao"
    assert len(root_agent.sub_agents) == 1
    assert root_agent.sub_agents[0] is agenda_agent
    assert agenda_agent.name == "gestao_agenda"
    assert agenda_agent.parent_agent is root_agent


def test_separacao_de_ferramentas_entre_agentes():
    triagem_tool_names = {fn.__name__ for fn in triagem_agent.tools}
    agenda_tool_names = {fn.__name__ for fn in agenda_agent.tools}

    assert "registrar_dados_paciente" in triagem_tool_names
    assert "agendar_consulta" not in triagem_tool_names
    assert "cancelar_consulta" not in triagem_tool_names

    assert {
        "consultar_especialistas",
        "agendar_consulta",
        "cancelar_consulta",
    }.issubset(agenda_tool_names)


def test_guardrails_explicitos_nos_prompts():
    triagem_lower = TRIAGEM_INSTRUCTION.lower()
    assert "pronto-socorro" in triagem_lower
    assert "samu" in triagem_lower
    assert "dor, aperto ou queimação no peito" in triagem_lower
    assert "falta de ar severa" in triagem_lower
    assert "nunca prescreva medicamentos" in triagem_lower
    assert "nunca feche diagnósticos médicos" in triagem_lower

    agenda_lower = AGENDA_INSTRUCTION.lower()
    assert "nunca pergunte novamente" in agenda_lower
    assert "proximo_horario_disponivel" in agenda_lower


def test_descoberta_compatibilidade_adk_web():
    repo_root = Path(__file__).resolve().parent.parent
    loader = AgentLoader(str(repo_root))
    agents = loader.list_agents()
    assert "clinica_saude" in agents
    loaded = loader.load_agent("clinica_saude")
    assert loaded.name == "triagem_recepcao"


def test_runner_e_renderizacao_de_estado_na_sessao():
    async def _run():
        session_service = InMemorySessionService()
        runner = Runner(
            agent=root_agent,
            app_name="clinica_saude_test",
            session_service=session_service,
        )
        session = await session_service.create_session(
            app_name="clinica_saude_test",
            user_id="paciente_1",
            session_id="sessao_1",
            state={
                "paciente_nome": "Fernanda Lima",
                "paciente_convenio": "Unimed",
            },
        )
        assert runner.agent.name == "triagem_recepcao"
        assert session.state["paciente_nome"] == "Fernanda Lima"

        # Verifica via InvocationContext mínimo que as variáveis opcionais de estado são resolvidas
        inv_ctx = runner._new_invocation_context(session=session)
        from google.adk.agents.readonly_context import ReadonlyContext

        ro_ctx = ReadonlyContext(inv_ctx)
        rendered = await instructions_utils.inject_session_state(
            AGENDA_INSTRUCTION, ro_ctx
        )
        assert "Fernanda Lima" in rendered
        assert "Unimed" in rendered
        assert "{paciente_nome?}" not in rendered

    asyncio.run(_run())
