"""Testes unitários para o repositório da clínica e ferramentas ADK."""

from __future__ import annotations

from pathlib import Path

import pytest

from clinica_saude import database, tools


@pytest.fixture(autouse=True)
def isolated_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Garante uma instância isolada do ClinicStore em cada teste."""
    runtime_file = tmp_path / "agenda_runtime.json"
    store = database.ClinicStore(runtime_path=runtime_file, persist=True)
    monkeypatch.setattr(database, "_default_store", store)
    return store


def test_consultar_especialistas_filtra_por_especialidade_e_convenio():
    resultado = tools.consultar_especialistas("Cardiologia", "Unimed")
    assert isinstance(resultado, list)
    assert len(resultado) == 2
    medicos = {item["medico"] for item in resultado}
    assert medicos == {"Dra. Helena Vasconcelos", "Dr. Ricardo Mendonça"}


def test_consultar_especialistas_normaliza_acentos_e_apelidos():
    resultado = tools.consultar_especialistas("clinico geral", "bradesco")
    assert len(resultado) == 1
    assert resultado[0]["medico"] == "Dr. Marcos Tavares"
    assert resultado[0]["especialidade"] == "Clínica Médica"


def test_consultar_especialistas_sem_cobertura_e_todos_convenios():
    assert tools.consultar_especialistas("Dermatologia", "Amil") == []
    todos_cardio = tools.consultar_especialistas("Cardiologia", "todos")
    assert len(todos_cardio) == 2


def test_agendar_medico_inexistente_retorna_lista_do_corpo_clinico():
    resposta = tools.agendar_consulta(
        paciente="Mariana Souza",
        medico="Dr. Inexistente",
        data_hora="2026-12-02 10:00",
        convenio="Unimed",
    )
    assert resposta["sucesso"] is False
    assert "Dra. Helena Vasconcelos" in resposta["medicos_disponiveis"]


def test_agendar_consulta_com_sucesso_remove_horario_e_gera_protocolo():
    resposta = tools.agendar_consulta(
        paciente="Ana Paula Costa",
        medico="Dra. Helena Vasconcelos",
        data_hora="2026-12-02 09:00",
        convenio="Unimed",
    )
    assert resposta["sucesso"] is True
    assert resposta["protocolo"].startswith("CSI-2026-")
    assert resposta["status"] == "confirmado"

    especialistas = tools.consultar_especialistas("Cardiologia", "Unimed")
    helena = next(m for m in especialistas if m["medico"] == "Dra. Helena Vasconcelos")
    assert "2026-12-02 09:00" not in helena["horarios_disponiveis"]


def test_agendar_horario_ocupado_retorna_erro_e_sugere_proximo_horario():
    # 2026-12-02 08:30 já está ocupado por João Silva no seed inicial
    resposta = tools.agendar_consulta(
        paciente="Carlos Eduardo",
        medico="Dra. Helena Vasconcelos",
        data_hora="2026-12-02 08:30",
        convenio="Unimed",
    )
    assert resposta["sucesso"] is False
    assert resposta["motivo"] == "horario_ocupado"
    assert "ocupado" in resposta["erro"].lower()
    assert resposta["proximo_horario_disponivel"] == "2026-12-02 09:00"


def test_agendar_convenio_nao_aceito_retorna_erro_tratado():
    resposta = tools.agendar_consulta(
        paciente="Mariana Souza",
        medico="Dra. Camila Ferreira",
        data_hora="2026-12-02 10:00",
        convenio="Amil",
    )
    assert resposta["sucesso"] is False
    assert "não atende" in resposta["erro"].lower()


def test_cancelar_consulta_libera_horario_novamente():
    # Cancela o agendamento inicial CSI-2026-0001 (Dra. Helena, 2026-12-02 08:30)
    cancelou = tools.cancelar_consulta("CSI-2026-0001")
    assert cancelou is True

    # Tentar cancelar novamente o mesmo protocolo retorna False
    assert tools.cancelar_consulta("CSI-2026-0001") is False

    # O horário liberado deve voltar para a agenda da Dra. Helena
    especialistas = tools.consultar_especialistas("Cardiologia", "Unimed")
    helena = next(m for m in especialistas if m["medico"] == "Dra. Helena Vasconcelos")
    assert "2026-12-02 08:30" in helena["horarios_disponiveis"]


def test_cancelar_protocolo_inexistente_retorna_false():
    assert tools.cancelar_consulta("CSI-9999-9999") is False


def test_registrar_dados_paciente_com_tool_context_simulado():
    class FakeToolContext:
        def __init__(self):
            self.state = {}

    ctx = FakeToolContext()
    res = tools.registrar_dados_paciente(
        nome="Lucas Mendes",
        convenio="Unimed",
        sintomas="dor de cabeça frequente",
        especialidade_sugerida="Neurologia",
        tool_context=ctx,
    )
    assert res["paciente_nome"] == "Lucas Mendes"
    assert ctx.state["paciente_convenio"] == "Unimed"
    assert ctx.state["especialidade_sugerida"] == "Neurologia"
