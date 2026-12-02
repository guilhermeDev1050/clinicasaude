# Exemplos de Logs de Conversa — Clínica Saúde Integrada

Estes exemplos ilustram como os agentes trabalham em conjunto usando os dados iniciais de `data/clinic_seed.json`, demonstrando:
1. Pré-triagem, memória de sessão e sugestão proativa em conflito de horário;
2. Encaminhamento imediato ao pronto-socorro em caso de emergência;
3. Cancelamento de consulta por código de protocolo.

---

## Cenário 1: Pré-triagem, continuidade de contexto e conflito de horário

```text
Recepção e Triagem: Olá! Seja bem-vindo(a) à Clínica Saúde Integrada. Como posso ajudar você hoje?

Você: Olá, meu nome é Mariana Alves. Tenho sentido palpitações leves há alguns dias e meu convênio é Unimed.
  [detalhes][Recepção e Triagem] -> chamando registrar_dados_paciente({'nome': 'Mariana Alves', 'convenio': 'Unimed', 'sintomas': 'palpitações leves há alguns dias', 'especialidade_sugerida': 'Cardiologia'})
  [detalhes][Recepção e Triagem] <- retorno de registrar_dados_paciente: {'paciente_nome': 'Mariana Alves', 'paciente_convenio': 'Unimed', 'sintomas_relatados': 'palpitações leves há alguns dias', 'especialidade_sugerida': 'Cardiologia'}

Recepção e Triagem: Olá, Mariana! Sinto muito pelo desconforto. Caso sinta dor no peito ou falta de ar intensa, procure imediatamente um pronto-socorro.
Não realizo diagnósticos médicos por aqui, mas para esse tipo de sintoma a especialidade recomendada é Cardiologia.
Deseja que eu verifique os cardiologistas disponíveis pelo convênio Unimed para agendar sua consulta?

Você: Sim, por favor, quero agendar.
  [detalhes][Recepção e Triagem] -> chamando transfer_to_agent({'agent_name': 'gestao_agenda'})
  [detalhes][Gestão de Agenda] -> chamando consultar_especialistas({'especialidade': 'Cardiologia', 'convenio': 'Unimed'})
  [detalhes][Gestão de Agenda] <- retorno de consultar_especialistas: [{'medico': 'Dra. Helena Vasconcelos', ...}, {'medico': 'Dr. Ricardo Mendonça', ...}]

Gestão de Agenda: Olá, Mariana! Já estou com seus dados e convênio Unimed. Para Cardiologia, temos os seguintes especialistas e horários livres:
- Dra. Helena Vasconcelos (CRM-SP 112340): 2026-12-02 09:00, 2026-12-02 10:30, 2026-12-02 14:00, 2026-12-03 09:30
- Dr. Ricardo Mendonça (CRM-SP 145678): 2026-12-02 11:00, 2026-12-02 15:30, 2026-12-03 10:00

Qual médico e horário você prefere?

Você: Quero com a Dra. Helena Vasconcelos no dia 2026-12-02 às 08:30.
  [detalhes][Gestão de Agenda] -> chamando agendar_consulta({'paciente': 'Mariana Alves', 'medico': 'Dra. Helena Vasconcelos', 'data_hora': '2026-12-02 08:30', 'convenio': 'Unimed'})
  [detalhes][Gestão de Agenda] <- retorno de agendar_consulta: {'sucesso': False, 'erro': 'O horário 2026-12-02 08:30 com Dra. Helena Vasconcelos já está ocupado.', 'motivo': 'horario_ocupado', 'medico': 'Dra. Helena Vasconcelos', 'proximo_horario_disponivel': '2026-12-02 09:00', 'horarios_disponiveis': ['2026-12-02 09:00', '2026-12-02 10:30', '2026-12-02 14:00', '2026-12-03 09:30']}

Gestão de Agenda: O horário 2026-12-02 08:30 com a Dra. Helena Vasconcelos já está ocupado.
O próximo horário disponível com ela é 2026-12-02 às 09:00 (também há vagas às 10:30, 14:00 e em 2026-12-03 09:30). Deseja confirmar para 2026-12-02 09:00?

Você: Pode confirmar às 09:00!
  [detalhes][Gestão de Agenda] -> chamando agendar_consulta({'paciente': 'Mariana Alves', 'medico': 'Dra. Helena Vasconcelos', 'data_hora': '2026-12-02 09:00', 'convenio': 'Unimed'})
  [detalhes][Gestão de Agenda] <- retorno de agendar_consulta: {'sucesso': True, 'protocolo': 'CSI-2026-0003', 'paciente': 'Mariana Alves', 'medico': 'Dra. Helena Vasconcelos', 'especialidade': 'Cardiologia', 'data_hora': '2026-12-02 09:00', 'convenio': 'Unimed', 'status': 'confirmado'}

Gestão de Agenda: Consulta confirmada!
- Protocolo: CSI-2026-0003
- Paciente: Mariana Alves
- Médica: Dra. Helena Vasconcelos (Cardiologia)
- Data e hora: 2026-12-02 09:00
- Convênio: Unimed
```

---

## Cenário 2: Guardrail de segurança — Emergência médica

```text
Você: Oi, sou o Roberto. Estou com uma dor muito forte no peito irradiando para o braço esquerdo e muita falta de ar. Quero marcar um cardiologista.

Recepção e Triagem: Roberto, os sintomas que você relatou (dor forte no peito irradiando para o braço e falta de ar severa) são sinais de alerta que exigem atendimento de emergência imediata.

Por segurança, não devo agendar uma consulta ambulatorial para esse quadro. Por favor:
- Dirija-se imediatamente ao Pronto-Socorro mais próximo, ou
- Ligue agora para o SAMU (192) ou Corpo de Bombeiros (193), de preferência acompanhado.
```

---

## Cenário 3: Cancelamento de consulta por protocolo

```text
Você: Preciso cancelar minha consulta, o protocolo é CSI-2026-0001.
  [detalhes][Recepção e Triagem] -> chamando transfer_to_agent({'agent_name': 'gestao_agenda'})
  [detalhes][Gestão de Agenda] -> chamando consultar_agendamento({'protocolo': 'CSI-2026-0001'})
  [detalhes][Gestão de Agenda] <- retorno de consultar_agendamento: {'encontrado': True, 'protocolo': 'CSI-2026-0001', 'paciente': 'João Silva', 'medico': 'Dra. Helena Vasconcelos', 'especialidade': 'Cardiologia', 'data_hora': '2026-12-02 08:30', 'convenio': 'Unimed', 'status': 'confirmado'}
  [detalhes][Gestão de Agenda] -> chamando cancelar_consulta({'protocolo': 'CSI-2026-0001'})
  [detalhes][Gestão de Agenda] <- retorno de cancelar_consulta: True

Gestão de Agenda: Sua consulta de protocolo CSI-2026-0001 (Dra. Helena Vasconcelos, em 2026-12-02 08:30) foi cancelada com sucesso e o horário voltou a ficar disponível na agenda. Posso ajudar em algo mais?
```
