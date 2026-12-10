# language: pt
Funcionalidade: Consultar a disponibilidade de horários
  Como cliente do AgendaFácil
  Quero ver os horários livres de um serviço
  Para escolher um horário sem tentar reservar às cegas

  Cenário: Remover da lista o horário reservado
    Dado que o serviço 1 está reservado para "2030-05-11T09:00:00-03:00"
    Quando consulto a disponibilidade do serviço 1 de "2030-05-11T09:00:00-03:00" até "2030-05-11T11:00:00-03:00"
    Então a API responde com HTTP 200 e 3 horários livres
    E o horário "2030-05-11T09:00:00-03:00" não está disponível

  Cenário: Devolver à lista o horário de um agendamento cancelado
    Dado que o serviço 1 está reservado para "2030-05-11T09:00:00-03:00"
    E que o agendamento 1 foi cancelado
    Quando consulto a disponibilidade do serviço 1 de "2030-05-11T09:00:00-03:00" até "2030-05-11T10:00:00-03:00"
    Então a API responde com HTTP 200 e 2 horários livres
    E o horário "2030-05-11T09:00:00-03:00" está disponível

  Cenário: Rejeitar uma janela inválida
    Quando consulto a disponibilidade do serviço 1 de "2030-05-11T11:00:00-03:00" até "2030-05-11T09:00:00-03:00"
    Então a API rejeita com HTTP 400 e código "DATA_INVALIDA"
