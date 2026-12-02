"""Interface interativa de terminal (CLI) para a Clínica Saúde Integrada."""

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

APP_NAME = "clinica_saude_integrada"
DEFAULT_USER_ID = "paciente_cli"


def _extract_text(content: types.Content | None) -> str:
    if not content or not content.parts:
        return ""
    texts = [part.text for part in content.parts if getattr(part, "text", None)]
    return "\n".join(texts).strip()


async def _send_turn(
    runner: Runner,
    user_id: str,
    session_id: str,
    user_message: str,
    debug: bool = False,
) -> None:
    content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=user_message)],
    )
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=content,
    ):
        if debug:
            for call in event.get_function_calls():
                print(f"  [debug][{event.author}] -> tool {call.name}({call.args})")
            for resp in event.get_function_responses():
                print(f"  [debug][{event.author}] <- result {resp.name}: {resp.response}")

        if event.is_final_response():
            text = _extract_text(event.content)
            if text:
                print(f"\n[{event.author}] {text}\n")


async def run_cli(debug: bool = False) -> None:
    """Executa o loop interativo de atendimento no terminal."""
    load_dotenv()

    if not os.getenv("GOOGLE_API_KEY") and not os.getenv("GEMINI_API_KEY"):
        print(
            "ERRO: Variável de ambiente GOOGLE_API_KEY (ou GEMINI_API_KEY) não configurada.\n"
            "Crie um arquivo .env a partir de .env.example e informe sua chave da API Gemini."
        )
        return

    session_service = InMemorySessionService()
    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    session_id = str(uuid.uuid4())
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=DEFAULT_USER_ID,
        session_id=session_id,
    )

    print("=" * 68)
    print("  Clínica Saúde Integrada — Núcleo Inteligente de Atendimento (ADK)")
    print("=" * 68)
    print("Comandos: 'sair' para encerrar | '/estado' memória da sessão")
    print("          '/nova' nova sessão    | '/resetar-agenda' restaura seed\n")

    while True:
        try:
            user_input = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando atendimento. Cuide-se!")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in {"sair", "exit", "quit"}:
            print("Atendimento encerrado. A Clínica Saúde Integrada agradece o contato!")
            break

        if cmd == "/estado":
            session = await session_service.get_session(
                app_name=APP_NAME,
                user_id=DEFAULT_USER_ID,
                session_id=session_id,
            )
            print(f"\n[Sessão {session_id[:8]}] Estado atual: {dict(session.state)}\n")
            continue

        if cmd == "/nova":
            session_id = str(uuid.uuid4())
            await session_service.create_session(
                app_name=APP_NAME,
                user_id=DEFAULT_USER_ID,
                session_id=session_id,
            )
            print("\n[Sistema] Nova sessão iniciada com memória limpa.\n")
            continue

        if cmd == "/resetar-agenda":
            get_store().reset()
            print("\n[Sistema] Agenda restaurada para os dados iniciais de clinic_seed.json.\n")
            continue

        await _send_turn(
            runner=runner,
            user_id=DEFAULT_USER_ID,
            session_id=session_id,
            user_message=user_input,
            debug=debug,
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="CLI interativo da Clínica Saúde Integrada usando Google ADK."
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Exibe chamadas de ferramentas e transferências entre agentes.",
    )
    args = parser.parse_args()
    asyncio.run(run_cli(debug=args.debug))


if __name__ == "__main__":
    main()
