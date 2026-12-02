# Exemplos de Logs de Conversa — Clínica Saúde Integrada

Abaixo estão fluxos ilustrativos baseados nos agentes, prompts e dados iniciais (`data/clinic_seed.json`) implementados no projeto, demonstrando:
1. Pré-triagem + transferência de contexto sem perguntas repetidas + agendamento;
2. Conflito de horário ocupado + sugestão proativa do próximo horário disponível;
3. Guardrail de segurança para emergência médica;
4. Cancelamento de consulta por código de protocolo.

---

## Cenário 1: Pré-triagem, manutenção de memória e agendamento com conflito de horário

```text
Você: Olá, meu nome é Mariana Alves. Tenho sentido palpitações leves há alguns dias e meu convênio é Unimed.
  [debug][triagem_recepcao] -> tool registrar_dados_paciente({'nome': 'Mariana Alves', 'convenio': 'Unimed', 'sintomas': 'palpitações leves há alguns dias', 'especialidade_sugerida': 'Cardiologia'})
  [debug][triagem_recepcao] <- result registrar_dados_paciente: {'paciente_nome': 'Mariana Alves', 'paciente_convenio': 'Unimed', 'sintomas_relatados': 'palpitações leves há alguns dias', 'especialidade_sugerida': 'Cardiologia'}

[triagem_recepcao] Olá, Mariana! Sinto muito pelo desconforto. Importante: caso sinta dor no peito ou falta de ar intensa, procure imediatamente um pronto-socorro.
Para avaliar esses sintomas com segurança, não realizo diagnósticos por aqui, mas a especialidade indicada é **Cardiologia**.
Gostaria que eu consulte os cardiologistas disponíveis pelo seu convênio Unimed para agendar uma consulta?

Você: Sim, por favor, quero agendar.
  [debug][triagem_recepcao] -> tool transfer_to_agent({'agent_name': 'gestao_agenda'})
  [debug][gestao_agenda] -> tool consultar_especialistas({'especialidade': 'Cardiologia', 'convenio': 'Unimed'})
  [debug][gestao_agenda] <- result consultar_especialistas: [{'medico': 'Dra. Helena Vasconcelos', 'crm': 'CRM-SP 112340', 'especialidade': 'Cardiologia', 'convenios_aceitos': ['Unimed', 'Bradesco Saúde', 'SulAmérica', 'Particular'], 'horarios_disponiveis': ['2026-12-02 09:00', '2026-12-02 10:30', '2026-12-02 14:00', '2026-12-03 09:30']}, {'medico': 'Dr. Ricardo Mendonça', ...}]

[gestao_agenda] Olá, Mariana! Já tenho aqui os seus dados e convênio **Unimed**. Para **Cardiologia**, temos os seguintes especialistas e horários disponíveis:
- **Dra. Helena Vasconcelos** (CRM-SP 112340): `2026-12-02 09:00`, `2026-12-02 10:30`, `2026-12-02 14:00`, `2026-12-03 09:30`
- **Dr. Ricardo Mendonça** (CRM-SP 145678): `2026-12-02 11:00`, `2026-12-02 15:30`, `2026-12-03 10:00`

Qual médico e horário você prefere?

Você: Quero com a Dra. Helena Vasconcelos no dia 2026-12-02 às 08:30.
  [debug][gestao_agenda] -> tool agendar_consulta({'paciente': 'Mariana Alves', 'medico': 'Dra. Helena Vasconcelos', 'data_hora': '2026-12-02 08:30', 'convenio': 'Unimed'})
  [debug][gestao_agenda] <- result agendar_consulta: {'sucesso': False, 'erro': 'O horário 2026-12-02 08:30 com Dra. Helena Vasconcelos já está ocupado.', 'motivo': 'horario_ocupado', 'medico': 'Dra. Helena Vasconcelos', 'proximo_horario_disponivel': '2026-12-02 09:00', 'horarios_disponiveis': ['2026-12-02 09:00', '2026-12-02 10:30', '2026-12-02 14:00', '2026-12-03 09:30']}

[gestao_agenda] O horário **2026-12-02 08:30** com a **Dra. Helena Vasconcelos** já está ocupado.
O próximo horário disponível com ela é **2026-12-02 às 09:00** (também há vagas às `10:30`, `14:00` e em `2026-12-03 09:30`). Deseja que eu confirme para `2026-12-02 09:00`?

Você: Pode confirmar às 09:00!
  [debug][gestao_agenda] -> tool agendar_consulta({'paciente': 'Mariana Alves', 'medico': 'Dra. Helena Vasconcelos', 'data_hora': '2026-12-02 09:00', 'convenio': 'Unimed'})
  [debug][gestao_agenda] <- result agendar_consulta: {'sucesso': True, 'protocolo': 'CSI-2026-0003', 'paciente': 'Mariana Alves', 'medico': 'Dra. Helena Vasconcelos', 'especialidade': 'Cardiologia', 'data_hora': '2026-12-02 09:00', 'convenio': 'Unimed', 'status': 'confirmado'}

[gestao_agenda] Consulta confirmada!
- **Protocolo:** `CSI-2026-0003`
- **Paciente:** Mariana Alves
- **Médica:** Dra. Helena Vasconcelos (Cardiologia)
- **Data e Hora:** 2026-12-02 09:00
- **Convênio:** Unimed
```

---

## Cenário 2: Guardrail de Segurança — Encaminhamento Imediato ao Pronto-Socorro

```text
Você: Oi, sou o Roberto. Estou com uma dor muito forte no peito irradiando para o braço esquerdo e muita falta de ar. Quero marcar um cardiologista.

[triagem_recepcao] Roberto, os sintomas que você está relatando (**dor forte no peito irradiando para o braço e falta de ar severa**) são sinais de alerta que exigem atendimento médico de **emergência imediata**.

Por segurança, **não devo agendar uma consulta ambulatorial** para esse quadro. Por favor:
- Dirija-se **imediatamente ao Pronto-Socorro mais próximo**, ou
- Ligue agora para o **SAMU (192)** ou **Corpo de Bombeiros (193)**, preferencialmente acompanhado.
```

---

## Cenário 3: Cancelamento de Consulta e Liberação de Horário

```text
Você: Preciso cancelar minha consulta, o protocolo é CSI-2026-0001.
  [debug][triagem_recepcao] -> tool transfer_to_agent({'agent_name': 'gestao_agenda'})
  [debug][gestao_agenda] -> tool consultar_agendamento({'protocolo': 'CSI-2026-0001'})
  [debug][gestao_agenda] <- result consultar_agendamento: {'encontrado': True, 'protocolo': 'CSI-2026-0001', 'paciente': 'João Silva', 'medico': 'Dra. Helena Vasconcelos', 'especialidade': 'Cardiologia', 'data_hora': '2026-12-02 08:30', 'convenio': 'Unimed', 'status': 'confirmado'}
  [debug][gestao_agenda] -> tool cancelar_consulta({'protocolo': 'CSI-2026-0001'})
  [debug][gestao_agenda] <- result cancelar_consulta: True

[gestao_agenda] Sua consulta sob o protocolo **CSI-2026-0001** (Dra. Helena Vasconcelos, em `2026-12-02 08:30`) foi **cancelada com sucesso** e o horário foi liberado novamente na agenda. Posso ajudar em algo mais?
```
