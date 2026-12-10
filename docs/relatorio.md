# Relatório de testes do AgendaFácil

Execuções realizadas em 9 e 10 de dezembro de 2026. O escopo cobre os cinco requisitos funcionais: catálogo de serviços (RF01), criação (RF02), consulta (RF03), cancelamento (RF04) e disponibilidade de horários (RF05).

## BDD

O Behave executou os passos em português contra os endpoints Flask, com SQLite em disco. Cada cenário recebeu um banco temporário e o mesmo horário de referência para permitir a repetição em outras datas.

| Cenário | Comportamento verificado | Tipo | Resultado |
| --- | --- | --- | --- |
| Confirmar e persistir um horário disponível | O catálogo contém o serviço, a API retorna `201` e a mesma reserva aparece na consulta. | Sucesso | Passou |
| Rejeitar uma data passada | A API retorna `400` com `DATA_PASSADA` e o banco fica vazio. | Falha (RN03) | Passou |
| Impedir uma sobreposição entre serviços | Uma reserva de 60 minutos impede outra que começaria 45 minutos depois. A API retorna `409` com `HORARIO_OCUPADO`. | Regra de negócio (RN04) | Passou |
| Aceitar a fronteira entre reservas | Uma reserva pode começar no minuto em que a anterior termina. | Regra de negócio (RN04) | Passou |
| Cancelar um agendamento ativo | `PATCH .../cancel` retorna `200` e o agendamento passa a `cancelado`. | Sucesso (RF04) | Passou |
| Rejeitar o cancelamento de um agendamento já cancelado | A API retorna `409` com `AGENDAMENTO_JA_CANCELADO`. | Falha (RN05) | Passou |
| Liberar o horário depois do cancelamento | Um horário ocupado por reserva cancelada aceita nova reserva (`201`). | Regra de negócio (RN06) | Passou |
| Remover da lista o horário reservado | A consulta de disponibilidade não lista o horário reservado e lista os demais. | Sucesso (RF05) | Passou |
| Devolver à lista o horário de um agendamento cancelado | Após o cancelamento, o horário volta a aparecer como livre. | Regra de negócio (RN06) | Passou |
| Rejeitar uma janela inválida | Uma janela com `ate` anterior a `de` retorna `400` com `DATA_INVALIDA`. | Falha | Passou |

Dez cenários e 40 passos passaram. Veja os cenários em [agendamento.feature](../features/agendamento.feature), [cancelamento.feature](../features/cancelamento.feature) e [disponibilidade.feature](../features/disponibilidade.feature), o [código dos passos](../features/steps/) e a [saída do Behave](../evidencias/bdd.log). Casos de borda (ids fora do intervalo do SQLite, migração de um banco anterior, parâmetros inválidos, janela de 7 dias) estão em `tests/test_api_agendamentos.py` e `tests/test_api_disponibilidade.py`.

## Injeção de falhas

Os cinco testes começam com uma reserva anterior e verificam três coisas: a resposta da API, a consistência dos dados depois da falha e a recuperação depois de removê-la.

| # | Funcionalidade | Ponto de injeção e mecanismo | Resposta esperada | Resultado observado |
| --- | --- | --- | --- | --- |
| 1 | RF02/RF05 · Reservar | `unittest.mock` faz a verificação de conflito lançar `sqlite3.OperationalError`. | `503` `PERSISTENCIA_INDISPONIVEL`, nada gravado. | `503`, reserva original preservada; após remover o mock, `201`. |
| 2 | RF02 · Reservar | Trigger `AFTER INSERT` com `RAISE(FAIL)`: erro de constraint depois da inserção. | `500` `ERRO_INTERNO` (repetir não resolve), rollback completo. | `500`, a inserção foi desfeita e o horário ficou livre; após remover o trigger, `201`. |
| 3 | RF04 · Cancelar | Trigger `BEFORE UPDATE OF status` com `RAISE(FAIL)`: falha ao atualizar o status. | `500`, agendamento ainda `ativo`, horário ainda ocupado. | `500`, nova reserva no mesmo horário retornou `409`; removida a falha, o cancelamento deu `200` e o horário foi liberado. |
| 4 | RF02 · Reservar | Contenção real: outra conexão mantém `BEGIN IMMEDIATE` e a API usa espera curta. | `503` com `Retry-After: 1`, nada gravado. | `503` com `Retry-After: 1`; liberado o bloqueio, `201`. |
| 5 | RF05 · Disponibilidade | `unittest.mock` faz o acesso ao banco lançar `sqlite3.OperationalError`. | `503`, nenhuma escrita. | `503`; sem a falha, a consulta devolveu os 7 horários livres esperados. |

Os cinco testes passaram. A resposta ao cliente é genérica e o log do servidor registra a causa. Veja o [código dos testes](../tests/test_fault_injection.py) e o [log das falhas](../evidencias/fault-injection.log).

### Análise e melhorias

- **Falhas 1, 4 e 5 (transitórias).** A API devolve `503` e, no caso de bloqueio, `Retry-After`. Nenhum dado foi gravado. Melhoria: tentar de novo no servidor com espera crescente e limitada antes de devolver `503`, e reduzir o `timeout` de 5 s do `conectar`, que hoje faz o cliente esperar até 5 s antes do erro.
- **Falhas 2 e 3 (erros de constraint durante a escrita).** O rollback preservou a consistência e a resposta é `500`, não `503`, porque repetir a mesma requisição não resolve. Melhoria: chave de idempotência no `POST`, para que o cliente possa repetir com segurança quando não souber se a reserva foi gravada, e identificador de correlação no log e na resposta.
- **Limitações.** Os testes usam SQLite local em um único processo. Falhas de rede, de disco cheio e de queda do processo no meio da transação não são cobertas.

### Concorrência

`tests/test_concorrencia.py` dispara requisições simultâneas contra um banco em arquivo: 20 reservas no mesmo horário resultam em um `201` e 19 `409`; 12 reservas parcialmente sobrepostas resultam em um `201` e nenhuma sobreposição no banco; 10 cancelamentos do mesmo agendamento resultam em um `200` e 9 `409`. Para confirmar que o teste detecta o defeito, removemos `BEGIN IMMEDIATE` de uma cópia do código: o teste falhou nas 5 execuções. Veja o [log](../evidencias/concorrencia.log).

## Desempenho

O k6 v2.4.0 executou dois experimentos sequenciais de 60 segundos com usuários virtuais constantes, sem pausas entre requisições de cada usuário. As duas medições usaram `GET /appointments`, HTTP local e a mesma instância do servidor Waitress com oito threads. O banco temporário foi preenchido com 100 agendamentos sintéticos. Uma sequência de cinco consultas aqueceu a rota antes de cada rodada. O hash SHA-256 da resposta foi conferido antes, entre e depois das medições. [Documentação do executor de usuários virtuais constantes](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-vus/)

| Métrica | A · 10 usuários | B · 30 usuários |
| --- | ---: | ---: |
| Duração configurada | 60 s | 60 s |
| Duração medida, incluindo o encerramento | 60,011 s | 60,072 s |
| Tempo médio de resposta | 26,75 ms | 85,08 ms |
| Tempo de resposta p95 | 47,19 ms | 131,64 ms |
| Requisições por segundo | 372,92 | 352,13 |
| Requisições | 22.379 | 21.153 |
| Taxa de erros | 0,00% | 0,00% |

### Interpretação

- **Latência.** Com 30 usuários, a média aumentou 58,33 ms e o p95 aumentou 84,45 ms. O p95 ficou 2,79 vezes maior.
- **Vazão.** A vazão caiu 5,57% mesmo com mais usuários tentando acessar o endpoint. Nesta medição, a fila de solicitações e a disputa por recursos são hipóteses para investigar. Seria preciso medir o processamento de cada etapa para identificar o gargalo.
- **Erros.** O k6 registrou zero erros nas 43.532 requisições dos dois experimentos.
- **Limites da medição.** Houve uma rodada por nível de carga em uma única máquina Linux x86_64 com 20 CPUs lógicas (ver ambiente.json), compartilhada pelo servidor e pelo gerador de carga. Os resultados avaliam apenas a rota de leitura sobre uma base de 100 registros.

### Possíveis melhorias

1. Paginar a listagem para reduzir o volume de JSON por requisição em bases maiores.
2. Medir separadamente o tempo de consulta no SQLite, serialização do JSON e espera na fila do servidor. Usar esses dados para escolher a próxima otimização.
3. Repetir as medições em ordem alternada, com mais rodadas, um gerador em outra máquina e uma base maior. Incluir também a rota de criação para avaliar a escrita concorrente.

Consulte o [roteiro de execução](../scripts/desempenho.py), o [script k6](../scripts/carga.js), o [ambiente](../evidencias/ambiente.json), o [log integral](../evidencias/desempenho.log) e os resumos dos experimentos [A](../evidencias/experimento-A.json) e [B](../evidencias/experimento-B.json).
