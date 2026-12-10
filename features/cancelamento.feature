# language: pt
Funcionalidade: Cancelar um agendamento
  Como cliente do AgendaFácil
  Quero cancelar um agendamento existente
  Para liberar o horário reservado

  Cenário: Cancelar um agendamento ativo
    Dado que o serviço 1 está reservado para "2030-05-11T09:00:00-03:00"
    Quando cancelo o agendamento 1
    Então a API confirma o cancelamento com HTTP 200
    E o agendamento 1 está com status "cancelado"

  Cenário: Rejeitar o cancelamento de um agendamento já cancelado
    Dado que o serviço 1 está reservado para "2030-05-11T09:00:00-03:00"
    E que o agendamento 1 foi cancelado
    Quando cancelo o agendamento 1
    Então a API rejeita com HTTP 409 e código "AGENDAMENTO_JA_CANCELADO"

  Cenário: Liberar o horário depois do cancelamento
    Dado que o serviço 2 está reservado para "2030-05-11T09:00:00-03:00"
    E que o agendamento 1 foi cancelado
    Quando solicito o serviço 1 para "2030-05-11T09:30:00-03:00"
    Então a API confirma a reserva com HTTP 201
    E a consulta mostra 2 agendamentos
