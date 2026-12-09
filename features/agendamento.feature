# language: pt
Funcionalidade: Reservar um horário para um serviço
  Como cliente do AgendaFácil
  Quero reservar um horário para um serviço do catálogo
  Para ter uma confirmação da minha reserva

  Cenário: Confirmar e persistir um horário disponível
    Dado que o serviço 1 está no catálogo
    Quando solicito o serviço 1 para "2030-05-11T09:00:00-03:00"
    Então a API confirma a reserva com HTTP 201
    E a reserva confirmada aparece na consulta de agendamentos

  Cenário: Rejeitar uma data passada
    Dado que o serviço 1 está no catálogo
    Quando solicito o serviço 1 para "2030-05-09T09:00:00-03:00"
    Então a API rejeita com HTTP 400 e código "DATA_PASSADA"
    E a consulta mostra 0 agendamentos

  Cenário: Impedir uma sobreposição entre serviços
    Dado que o serviço 2 está reservado para "2030-05-11T09:00:00-03:00"
    Quando solicito o serviço 1 para "2030-05-11T09:45:00-03:00"
    Então a API rejeita com HTTP 409 e código "HORARIO_OCUPADO"
    E a consulta mostra 1 agendamento

  Cenário: Aceitar um horário que começa quando o anterior termina
    Dado que o serviço 2 está reservado para "2030-05-11T09:00:00-03:00"
    Quando solicito o serviço 1 para "2030-05-11T10:00:00-03:00"
    Então a API confirma a reserva com HTTP 201
    E a consulta mostra 2 agendamentos
