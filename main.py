"""Interface interativa no terminal para atendimento da Clínica Saúde Integrada."""

from __future__ import annotations

import argparse
import asyncio
import os
import uuid

from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from clinica_saude.agent import root_agent
from clinica_saude.database import get_store

NOME_APLICACAO = "clinica_saude_integrada"
USUARIO_PADRAO = "paciente_terminal"

NOMES_EXIBICAO_AGENTES: dict[str, str] = {
    "triagem_recepcao": "Recepção e Triagem",
    "gestao_agenda": "Gestão de Agenda",
}


def _rotulo_agente(autor: str) -> str:
    return NOMES_EXIBICAO_AGENTES.get(autor, autor)


def _extrair_texto(conteudo: types.Content | None) -> str:
    if not conteudo or not conteudo.parts:
        return ""
    textos = [parte.text for parte in conteudo.parts if getattr(parte, "text", None)]
    return "\n".join(textos).strip()


def _exibir_estado_sessao(estado: dict) -> None:
    campos = [
        ("Nome do paciente", estado.get("paciente_nome") or "Não informado"),
        ("Convênio", estado.get("paciente_convenio") or "Não informado"),
        ("Sintomas relatados", estado.get("sintomas_relatados") or "Não informados"),
        ("Especialidade", estado.get("especialidade_sugerida") or "Não definida"),
        ("Último protocolo", estado.get("ultimo_protocolo") or "Nenhum"),
    ]
    print("\n--- Dados salvos nesta conversa ---")
    for rotulo, valor in campos:
        print(f"  {rotulo}: {valor}")
    print("-----------------------------------\n")


async def _enviar_mensagem(
    runner: Runner,
    id_usuario: str,
    id_sessao: str,
    mensagem_usuario: str,
    mostrar_detalhes: bool = False,
) -> None:
    conteudo = types.Content(
        role="user",
        parts=[types.Part.from_text(text=mensagem_usuario)],
    )
    try:
        async for evento in runner.run_async(
            user_id=id_usuario,
            session_id=id_sessao,
            new_message=conteudo,
        ):
            rotulo = _rotulo_agente(evento.author)
            erro_evento = getattr(evento, "error_message", None)
            if erro_evento:
                codigo = getattr(evento, "error_code", "API")
                print(f"\n[Aviso do modelo ({codigo})]: {erro_evento}\n")
                continue

            if mostrar_detalhes:
                for chamada in evento.get_function_calls():
                    print(f"  [detalhes][{rotulo}] -> chamando {chamada.name}({chamada.args})")
                for resposta in evento.get_function_responses():
                    print(f"  [detalhes][{rotulo}] <- retorno de {resposta.name}: {resposta.response}")

            if evento.is_final_response():
                texto = _extrair_texto(evento.content)
                if texto:
                    print(f"\n{rotulo}: {texto}\n")
    except Exception as erro:
        print(
            f"\n[Aviso] Não foi possível concluir a resposta do modelo no momento: {erro}\n"
            "Dica: se for instabilidade temporária ou limite de cota da API, tente novamente em alguns segundos.\n"
        )


async def executar_atendimento(mostrar_detalhes: bool = False) -> None:
    """Executa o loop interativo de atendimento ao paciente no terminal."""
    load_dotenv()

    if not os.getenv("GOOGLE_API_KEY") and not os.getenv("GEMINI_API_KEY"):
        print(
            "ERRO: Chave de API não configurada (GOOGLE_API_KEY ou GEMINI_API_KEY).\n"
            "Crie um arquivo .env baseado no .env.example e informe sua chave do Gemini."
        )
        return

    servico_sessao = InMemorySessionService()
    runner = Runner(
        agent=root_agent,
        app_name=NOME_APLICACAO,
        session_service=servico_sessao,
    )

    id_sessao = str(uuid.uuid4())
    await servico_sessao.create_session(
        app_name=NOME_APLICACAO,
        user_id=USUARIO_PADRAO,
        session_id=id_sessao,
    )

    print("=" * 68)
    print("  Clínica Saúde Integrada — Atendimento Virtual")
    print("=" * 68)
    print("Comandos: 'sair' para encerrar | '/estado' dados da conversa")
    print("          '/nova' nova conversa  | '/reiniciar-agenda' restaura horários\n")
    print("Recepção e Triagem: Olá! Seja bem-vindo(a) à Clínica Saúde Integrada. Como posso ajudar você hoje?\n")

    while True:
        try:
            entrada = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAtendimento encerrado. A Clínica Saúde Integrada deseja saúde e bem-estar!")
            break

        if not entrada:
            continue

        comando = entrada.lower()
        if comando in {"sair", "exit", "quit"}:
            print("Atendimento encerrado. A Clínica Saúde Integrada agradece o contato!")
            break

        if comando == "/estado":
            sessao = await servico_sessao.get_session(
                app_name=NOME_APLICACAO,
                user_id=USUARIO_PADRAO,
                session_id=id_sessao,
            )
            _exibir_estado_sessao(dict(sessao.state))
            continue

        if comando == "/nova":
            id_sessao = str(uuid.uuid4())
            await servico_sessao.create_session(
                app_name=NOME_APLICACAO,
                user_id=USUARIO_PADRAO,
                session_id=id_sessao,
            )
            print("\n[Sistema] Nova conversa iniciada.\n")
            print("Recepção e Triagem: Olá! Como posso ajudar você neste novo atendimento?\n")
            continue

        if comando in {"/reiniciar-agenda", "/resetar-agenda"}:
            get_store().reset()
            print("\n[Sistema] Agenda restaurada para os horários iniciais da clínica.\n")
            continue

        await _enviar_mensagem(
            runner=runner,
            id_usuario=USUARIO_PADRAO,
            id_sessao=id_sessao,
            mensagem_usuario=entrada,
            mostrar_detalhes=mostrar_detalhes,
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Atendimento virtual no terminal da Clínica Saúde Integrada."
    )
    parser.add_argument(
        "--detalhes",
        "--debug",
        dest="mostrar_detalhes",
        action="store_true",
        help="Mostra as chamadas de ferramentas e trocas entre os agentes.",
    )
    parser.add_argument(
        "--reiniciar-agenda",
        action="store_true",
        help="Restaura os horários e agendamentos iniciais antes de iniciar o atendimento.",
    )
    args = parser.parse_args()
    if args.reiniciar_agenda:
        get_store().reset()
        print("[Sistema] Agenda restaurada para os horários iniciais da clínica.")
    asyncio.run(executar_atendimento(mostrar_detalhes=args.mostrar_detalhes))


if __name__ == "__main__":
    main()
