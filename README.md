# Clínica Saúde Integrada — Atendimento Virtual Multiagente (Google ADK)

Núcleo inteligente de atendimento da **Clínica Saúde Integrada**, desenvolvido em Python com o **Google Agent Development Kit (`google-adk`)**. O sistema atua como uma recepção virtual capaz de acolher o paciente, fazer pré-triagem básica sem emitir diagnósticos, identificar emergências médicas, manter os dados do paciente na memória da conversa e consultar, marcar ou cancelar consultas.

---

## Diagrama da Arquitetura

O paciente pode conversar pelo terminal ou pela interface web do ADK. As duas opções chegam ao agente de triagem, que mantém os dados na sessão e encaminha as solicitações de agenda ao agente especializado.

```mermaid
flowchart TD
    P[Paciente] --> I{Canal de atendimento}
    I --> CLI[CLI: main.py]
    I --> WEB[ADK Web]
    CLI --> RUN[ADK Runner]
    RUN --> TRI[Agente de Triagem e Recepção]
    WEB --> TRI

    TRI --> EM{Sinais de emergência?}
    EM -->|Sim| URG[Orientar pronto-socorro ou SAMU 192]
    EM -->|Não| INT{Solicitação de agenda?}
    INT -->|Não| RESP[Responder ou continuar a triagem]
    INT -->|Sim| AGENDA[Agente de Gestão de Agenda]

    TRI --> MEM[registrar_dados_paciente]
    MEM --> SESS[(Estado da sessão ADK)]

    AGENDA --> TOOLS[Ferramentas de agenda]
    TOOLS --> STORE[ClinicStore]
    STORE <--> JSON[(agenda_runtime.json)]
    SEED[(clinic_seed.json)] --> STORE
```

---

## Como o Sistema Funciona

Em vez de um único agente fazendo tudo, a solução coordena **dois agentes especializados** que compartilham o histórico e o estado da sessão:

1. **Agente de Triagem e Recepção (`triagem_recepcao`) — Orquestrador**
   - Recebe o paciente de forma cordial e coleta nome, sintomas ou especialidade desejada e convênio (salvando na memória da sessão via `registrar_dados_paciente`).
   - **Regra de segurança (emergência):** ao identificar sinais de alerta como dor no peito, falta de ar severa, desmaio, sinais de AVC ou sangramento intenso, orienta imediatamente a ida ao **Pronto-Socorro** ou contato com o **SAMU (192)**, sem realizar agendamento.
   - **Restrição clínica:** nunca prescreve medicamentos nem fecha diagnósticos médicos, limitando-se a sugerir a especialidade adequada aos sintomas relatados.
   - Encaminha a conversa para o agente de agenda assim que o paciente quiser marcar, remarcar, cancelar ou consultar horários.

2. **Agente de Gestão de Agenda (`gestao_agenda`) — Especialista em Agenda**
   - Consulta médicos disponíveis por especialidade e convênio (`consultar_especialistas`) e lista especialidades e convênios atendidos (`listar_especialidades_e_convenios`).
   - Efetiva agendamentos com código de protocolo no formato `CSI-2026-XXXX` (`agendar_consulta`), salvando as alterações localmente em `data/agenda_runtime.json`.
   - Quando o paciente escolhe um horário já ocupado ou indisponível, retorna um erro tratado e **sugere proativamente o próximo horário disponível do mesmo médico**.
   - Cancela consultas pelo código de protocolo (`cancelar_consulta`), devolvendo o horário para a agenda do profissional, e consulta agendamentos existentes (`consultar_agendamento`).
   - Aproveita os dados já coletados na triagem (nome, convênio e especialidade) sem perguntar tudo de novo.

---

## Organização dos Arquivos

- **`clinica_saude/agent.py`**: define os agentes `triagem_recepcao` (orquestrador / `root_agent`) e `gestao_agenda`.
- **`clinica_saude/prompts.py`**: instruções de sistema com regras de pré-triagem, segurança, proibição de diagnóstico/prescrição e continuidade de contexto.
- **`clinica_saude/tools.py`**: ferramentas Python registradas no ADK (`consultar_especialistas`, `agendar_consulta`, `cancelar_consulta`, `registrar_dados_paciente`, `consultar_agendamento`, `listar_especialidades_e_convenios`).
- **`clinica_saude/database.py`**: camada de dados em JSON (`ClinicStore`) com normalização de acentos/apelidos de especialidades e convênios.
- **`data/clinic_seed.json`**: base inicial de médicos, especialidades, convênios, horários disponíveis e agendamentos de exemplo.
- **`main.py`**: atendimento interativo pelo terminal.
- **`tests/`**: testes automatizados das ferramentas e da estrutura dos agentes (`test_tools.py` e `test_agents.py`).
- **`examples/conversation_logs.md`**: exemplos completos de conversas e respostas do sistema.

---

## Ferramentas Registradas no ADK

| Ferramenta | Assinatura | Função |
| :--- | :--- | :--- |
| **Consultar Especialistas** | `consultar_especialistas(especialidade, convenio) -> list` | Lista médicos da especialidade que aceitam o convênio (ou `"Particular"`, ou `"todos"`) e seus horários livres. |
| **Agendar Consulta** | `agendar_consulta(paciente, medico, data_hora, convenio) -> dict` | Valida o horário, grava a consulta e gera o protocolo (`CSI-2026-XXXX`). Se o horário estiver ocupado, devolve `proximo_horario_disponivel` do mesmo médico. |
| **Cancelar Consulta** | `cancelar_consulta(protocolo) -> bool` | Localiza a consulta pelo protocolo, cancela o registro e libera o horário novamente na agenda. |
| **Apoio e Memória** | `registrar_dados_paciente`, `consultar_agendamento`, `listar_especialidades_e_convenios` | Mantêm o contexto do paciente na sessão e facilitam remarcações e consultas de cobertura. |

### Dados Iniciais de Teste (`data/clinic_seed.json`)

A clínica inicia com especialistas de **Cardiologia**, **Clínica Médica**, **Dermatologia**, **Ortopedia**, **Pediatria**, **Neurologia** e **Gastroenterologia**, além de dois agendamentos pré-cadastrados para facilitar testes de conflito e cancelamento:

- **`CSI-2026-0001`**: João Silva | Dra. Helena Vasconcelos (Cardiologia) | `2026-12-02 08:30` | Unimed *(horário ocupado inicialmente)*
- **`CSI-2026-0002`**: Maria Oliveira | Dr. Marcos Tavares (Clínica Médica) | `2026-12-02 10:00` | Amil *(horário ocupado inicialmente)*

---

## Instalação e Configuração

1. Certifique-se de ter **Python 3.11 ou superior** instalado.
2. Crie e ative o ambiente virtual no PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(No Linux/macOS, use `source .venv/bin/activate`.)*

3. Instale as dependências:

```powershell
python -m pip install -r requirements.txt
```

4. Crie um arquivo chamado `.env` na pasta raiz do projeto e informe sua chave da API do Google Gemini:

```env
GOOGLE_API_KEY=sua_chave_api_gemini_aqui
ADK_MODEL=gemini-2.5-flash
```

Substitua `sua_chave_api_gemini_aqui` pela sua chave. Não compartilhe esse arquivo nem publique a chave.

---

## Como Executar

Execute os comandos a partir da pasta raiz do projeto. Escolha **uma** das opções abaixo.

### Opção 1: Chat no terminal (CLI)

No PowerShell, sem precisar ativar o ambiente virtual:

```powershell
.\.venv\Scripts\python.exe main.py
```

Para ver as chamadas das ferramentas e as trocas entre os agentes:

```powershell
.\.venv\Scripts\python.exe main.py --detalhes
```

Para restaurar a agenda inicial antes de iniciar:

```powershell
.\.venv\Scripts\python.exe main.py --reiniciar-agenda
```

Quando aparecer `Você:`, digite sua mensagem. Comandos disponíveis durante a conversa:
- `sair`: encerra o atendimento.
- `/estado`: mostra os dados do paciente salvos na memória da sessão atual.
- `/nova`: inicia uma nova conversa com memória limpa.
- `/reiniciar-agenda`: restaura os horários e agendamentos para o estado inicial de `data/clinic_seed.json`.

### Opção 2: Chat no navegador (ADK Web)

No PowerShell, inicie o servidor:

```powershell
.\.venv\Scripts\adk.exe web
```

Abra no navegador o endereço mostrado no terminal (normalmente `http://127.0.0.1:8000`) e selecione **`clinica_saude`**. Mantenha o terminal aberto enquanto usa a interface; para parar o servidor, pressione `Ctrl+C`.

> **Alternativa:** se você já ativou o ambiente virtual com `.\.venv\Scripts\Activate.ps1`, pode usar os comandos curtos `python main.py` ou `adk web` no lugar dos caminhos completos acima.

---

## Executando os Testes

Para rodar os testes automatizados (não exige chave de API):

```bash
pytest -v
```

Os testes validam busca de especialistas por convênio e especialidade, geração de protocolo no agendamento, sugestão de próximo horário em conflitos, liberação de horário no cancelamento, separação de ferramentas, regras de segurança nos prompts, descoberta pelo `adk web` e injeção de memória da sessão.

---

## Exemplos de Conversa

Os diálogos completos estão em [examples/conversation_logs.md](examples/conversation_logs.md). Abaixo está um exemplo resumido de conflito de horário seguido de confirmação:

```text
Você: Quero com a Dra. Helena Vasconcelos no dia 2026-12-02 às 08:30.
Gestão de Agenda: O horário 2026-12-02 08:30 com a Dra. Helena Vasconcelos já está ocupado.
O próximo horário disponível com ela é 2026-12-02 às 09:00. Deseja confirmar para 2026-12-02 09:00?

Você: Pode confirmar às 09:00!
Gestão de Agenda: Consulta confirmada! Protocolo CSI-2026-0003 | Dra. Helena Vasconcelos (Cardiologia) | 2026-12-02 09:00 | Unimed.
```
