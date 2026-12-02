"""Ferramentas (Function Tools) registradas no ADK para a Clínica Saúde Integrada."""

from __future__ import annotations

from typing import Any, Optional

from google.adk.tools import ToolContext

from .database import get_store


def registrar_dados_paciente(
    nome: str = "",
    convenio: str = "",
    sintomas: str = "",
    especialidade_sugerida: str = "",
    tool_context: Optional[ToolContext] = None,
) -> dict[str, Any]:
    """Salva ou atualiza os dados do paciente na memória da sessão atual.

    Use esta ferramenta assim que o paciente informar nome, convênio, sintomas
    ou especialidade desejada, para que outros agentes da sessão não precisem
    perguntar novamente.

    Args:
        nome: Nome completo ou primeiro nome do paciente.
        convenio: Nome do plano de saúde ou 'Particular'.
        sintomas: Descrição breve dos sintomas relatados pelo paciente.
        especialidade_sugerida: Especialidade médica indicada para o atendimento.
        tool_context: Contexto de sessão injetado automaticamente pelo ADK.

    Returns:
        Dicionário com o contexto atualizado do paciente na sessão.
    """
    dados = {
        "paciente_nome": nome.strip(),
        "paciente_convenio": convenio.strip(),
        "sintomas_relatados": sintomas.strip(),
        "especialidade_sugerida": especialidade_sugerida.strip(),
    }

    if tool_context is not None:
        for chave, valor in dados.items():
            if valor:
                tool_context.state[chave] = valor
        return {
            "paciente_nome": tool_context.state.get("paciente_nome", ""),
            "paciente_convenio": tool_context.state.get("paciente_convenio", ""),
            "sintomas_relatados": tool_context.state.get("sintomas_relatados", ""),
            "especialidade_sugerida": tool_context.state.get("especialidade_sugerida", ""),
        }

    return {k: v for k, v in dados.items() if v}


def consultar_especialistas(especialidade: str, convenio: str) -> list:
    """Retorna os médicos disponíveis para a especialidade e convênio informados.

    Args:
        especialidade: Especialidade médica desejada (ex: 'Cardiologia', 'Clínica Médica').
        convenio: Nome do convênio médico (ex: 'Unimed', 'Bradesco Saúde') ou 'Particular'.
            Use 'todos' para listar todos os especialistas da área e os convênios aceitos.

    Returns:
        Lista de dicionários contendo médico, CRM, especialidade, convênios aceitos
        e horários disponíveis.
    """
    return get_store().consultar_especialistas(
        especialidade=especialidade,
        convenio=convenio,
    )


def agendar_consulta(
    paciente: str,
    medico: str,
    data_hora: str,
    convenio: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """Valida se o horário está livre, registra a consulta e gera um protocolo.

    Caso o horário solicitado já esteja ocupado ou indisponível, retorna um erro
    tratado com o próximo horário disponível do mesmo médico para sugestão proativa.

    Args:
        paciente: Nome do paciente.
        medico: Nome completo ou sobrenome do médico (ex: 'Dra. Helena Vasconcelos').
        data_hora: Data e hora no formato 'YYYY-MM-DD HH:MM' (ex: '2026-12-02 09:00').
        convenio: Convênio informado pelo paciente ou 'Particular'.
        tool_context: Contexto de sessão injetado automaticamente pelo ADK.

    Returns:
        Dicionário com o resultado do agendamento, protocolo de confirmação ou erro tratado.
    """
    resultado = get_store().agendar_consulta(
        paciente=paciente,
        medico=medico,
        data_hora=data_hora,
        convenio=convenio,
    )
    if tool_context is not None and resultado.get("sucesso"):
        tool_context.state["paciente_nome"] = resultado["paciente"]
        tool_context.state["paciente_convenio"] = resultado["convenio"]
        tool_context.state["ultimo_protocolo"] = resultado["protocolo"]
    return resultado


def cancelar_consulta(protocolo: str) -> bool:
    """Localiza o agendamento pelo código de protocolo e libera o horário na agenda.

    Args:
        protocolo: Código do protocolo de confirmação (ex: 'CSI-2026-0001').

    Returns:
        True se a consulta foi encontrada e cancelada com sucesso, False caso contrário.
    """
    return get_store().cancelar_consulta(protocolo=protocolo)


def consultar_agendamento(protocolo: str) -> dict[str, Any]:
    """Consulta os detalhes de um agendamento existente pelo código de protocolo.

    Args:
        protocolo: Código do protocolo (ex: 'CSI-2026-0001').

    Returns:
        Dicionário indicando se o agendamento foi encontrado e seus detalhes.
    """
    return get_store().consultar_agendamento(protocolo=protocolo)


def listar_especialidades_e_convenios() -> dict[str, Any]:
    """Lista todas as especialidades médicas e convênios aceitos pela clínica.

    Returns:
        Dicionário com as listas de 'especialidades' e 'convenios'.
    """
    return get_store().listar_especialidades_e_convenios()
