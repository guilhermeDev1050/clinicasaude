# Clínica Saúde Integrada — Núcleo Inteligente de Atendimento (Google ADK)

Sistema multiagente desenvolvido em Python com o **Google Agent Development Kit (`google-adk`)** para o atendimento virtual da **Clínica Saúde Integrada**, contemplando pré-triagem segura sem diagnósticos, guardrail de emergência médica, memória de sessão compartilhada e gestão de agenda via ferramentas registradas no ADK.

---

## Arquitetura Multiagente

O sistema é estruturado com **dois agentes especializados coordenados** (não monolítico):

```text
Paciente
   │
   ▼
[triagem_recepcao] (LlmAgent - Orquestrador / root_agent)
   ├── Ferramentas: registrar_dados_paciente, listar_especialidades_e_convenios
   ├── Guardrail de Segurança: sinais de alerta -> Pronto-Socorro / SAMU (192)
   ├── Restrição Clínica: nunca prescreve medicamentos nem fecha diagnósticos
   │
   └── transfer_to_agent ──▶ [gestao_agenda] (LlmAgent - Subagente)
                                 ├── consultar_especialistas(especialidade, convenio) -> list
                                 ├── agendar_consulta(paciente, medico, data_hora, convenio) -> dict
                                 ├── cancelar_consulta(protocolo) -> bool
                                 ├── consultar_agendamento(protocolo) -> dict
                                 └── listar_especialidades_e_convenios() -> dict
```

### Responsabilidades dos Agentes
1. **Agente de Triagem e Recepção (`triagem_recepcao`)**:
   - Recebe o paciente e coleta nome, sintomas ou especialidade desejada e convênio.
   - Persiste os dados na memória da sessão (`ToolContext.state`) por meio de `registrar_dados_paciente`.
   - Aplica o **guardrail de segurança**: ao detectar sintomas graves (dor no peito, falta de ar severa, perda de consciência, sinais de AVC, sangramento intenso), orienta imediatamente a busca por Pronto-Socorro ou SAMU (192) e bloqueia o agendamento ambulatorial.
   - Possui instrução explícita para **nunca prescrever medicamentos ou fechar diagnósticos**, sugerindo apenas a especialidade médica adequada.
   - Roteia a conversa para `gestao_agenda` quando o paciente deseja marcar, remarcar, cancelar ou consultar horários.

2. **Agente de Gestão de Agenda (`gestao_agenda`)**:
   - Consulta especialistas e horários livres compatíveis com o convênio (`consultar_especialistas`).
   - Valida disponibilidade, registra novas consultas em persistência local (`data/agenda_runtime.json`, inicializada a partir de `data/clinic_seed.json`) e gera protocolo `CSI-2026-XXXX` (`agendar_consulta`).
   - Em caso de tentativa de agendamento em horário já ocupado ou indisponível, retorna erro tratado com `proximo_horario_disponivel` para o mesmo médico e sugere proativamente essa alternativa ao paciente.
   - Cancela agendamentos por protocolo (`cancelar_consulta`), liberando o horário de volta na agenda do médico.
   - Lê os dados da sessão (`{paciente_nome?}`, `{paciente_convenio?}`, `{especialidade_sugerida?}`) sem perguntar novamente o que já foi informado na triagem.

---

## Estrutura do Repositório

```text
.
├── clinica_saude/
│   ├── __init__.py          # Exporta root_agent para descoberta do ADK
│   ├── agent.py             # Definição de triagem_recepcao (root_agent) e gestao_agenda
│   ├── prompts.py           # System Prompts com guardrails e regras de negócio
│   ├── database.py          # ClinicStore com persistência JSON, normalização e locks
│   └── tools.py             # Ferramentas Python registradas como FunctionTools no ADK
├── data/
│   └── clinic_seed.json     # Base inicial de especialistas, convênios, horários e protocolos
├── examples/
│   └── conversation_logs.md # Exemplos completos de logs de conversa
├── tests/
│   ├── test_tools.py        # Testes unitários das ferramentas e regras de agenda
│   └── test_agents.py       # Testes da hierarquia de agentes, prompts e SessionState
├── main.py                  # Interface interativa via terminal (loop while + Runner)
├── pyproject.toml           # Metadados do projeto e configuração do pytest
├── requirements.txt         # Dependências Python
└── .env.example             # Modelo de variáveis de ambiente
```

---

## Pré-requisitos e Instalação

1. **Python 3.11+** instalado.
2. Crie e ative um ambiente virtual:

```bash
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate
```

3. Instale as dependências:

```bash
pip install -r requirements.txt
```

4. Configure a chave da API Gemini criando um arquivo `.env` na raiz (baseado em `.env.example`):

```env
GOOGLE_API_KEY=sua_chave_api_gemini_aqui
ADK_MODEL=gemini-2.5-flash
```

---

## Como Executar

### Opção 1: Via Terminal (CLI interativo)

Execute o loop interativo usando o `Runner` e `InMemorySessionService` do ADK:

```bash
python main.py
```

Para visualizar em tempo real as chamadas de ferramentas e transferências entre agentes, utilize `--debug`:

```bash
python main.py --debug
```

Comandos disponíveis dentro do CLI:
- `sair`: encerra o atendimento.
- `/estado`: exibe os dados salvos atualmente na memória da sessão (`session.state`).
- `/nova`: inicia uma nova sessão limpa.
- `/resetar-agenda`: restaura a agenda para o estado inicial de `data/clinic_seed.json`.

### Opção 2: Via Interface Web Nativa do ADK (`adk web`)

Na raiz do repositório, execute:

```bash
adk web
```

Acesse o endereço exibido no terminal (por padrão `http://127.0.0.1:8000`), selecione o agente **`clinica_saude`** e acompanhe os eventos de diálogo, memória de sessão e transferências entre `triagem_recepcao` e `gestao_agenda`.

---

## Executando os Testes Automatizados

```bash
pytest -v
```

Os testes cobrem:
- Filtragem de especialistas por especialidade (incluindo acentos e apelidos como `"clínico geral"`) e convênio;
- Confirmação de agendamento com remoção do horário e geração de protocolo;
- Retorno de erro tratado e sugestão do próximo horário disponível em conflito de agenda;
- Cancelamento por protocolo (`bool`) com liberação do horário na agenda;
- Arquitetura não monolítica (`triagem_recepcao` -> `gestao_agenda`), separação de ferramentas, guardrails nos prompts, compatibilidade com `AgentLoader` (`adk web`) e injeção de `SessionState`.

---

## Exemplos de Logs de Conversa

Consulte os cenários completos (triagem + agendamento com memória compartilhada, conflito de horário ocupado, guardrail de emergência médica e cancelamento por protocolo) em [examples/conversation_logs.md](examples/conversation_logs.md).

Trecho resumido do fluxo de conflito de horário e confirmação:

```text
Você: Quero com a Dra. Helena Vasconcelos no dia 2026-12-02 às 08:30.
[gestao_agenda] O horário 2026-12-02 08:30 com a Dra. Helena Vasconcelos já está ocupado.
O próximo horário disponível com ela é 2026-12-02 às 09:00. Deseja que eu confirme para 2026-12-02 09:00?

Você: Pode confirmar às 09:00!
[gestao_agenda] Consulta confirmada! Protocolo: CSI-2026-0003 | Dra. Helena Vasconcelos (Cardiologia) | 2026-12-02 09:00 | Unimed.
```
