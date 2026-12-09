# Relatório de testes do AgendaFácil

Execuções realizadas em 9 de dezembro de 2026. O escopo cobre o catálogo de serviços (RF01), a criação de agendamentos (RF02), a consulta de agendamentos (RF03) e a validação de disponibilidade (RF05).

## BDD

O Behave executou os passos em português contra os endpoints Flask, com SQLite em disco. Cada cenário recebeu um banco temporário e o mesmo horário de referência para permitir a repetição em outras datas.

| Cenário | Comportamento verificado | Resultado |
| --- | --- | --- |
| Confirmar e persistir um horário disponível | O catálogo contém o serviço, a API retorna `201` e a mesma reserva aparece na consulta. | Passou |
| Rejeitar uma data passada | A API retorna `400` com `DATA_PASSADA` e o banco fica vazio. | Passou |
| Impedir uma sobreposição entre serviços | Uma reserva de 60 minutos impede outra que começaria 45 minutos depois. A API retorna `409` com `HORARIO_OCUPADO` e mantém a primeira reserva. | Passou |
| Aceitar a fronteira entre reservas | Uma reserva pode começar no minuto em que a anterior termina. A API retorna `201` e a consulta mostra as duas reservas. | Passou |

Quatro cenários e 16 passos passaram. Veja os [cenários em Gherkin](../features/agendamento.feature), o [código dos passos](../features/steps/agendamento.py) e a [saída do Behave](../evidencias/bdd.log).

## Injeção de falhas

Os dois testes exercitam a criação de agendamentos. Cada teste começa com uma reserva anterior e envia uma segunda solicitação válida para um horário livre. A resposta esperada é `503` com `PERSISTENCIA_INDISPONIVEL`, seguida de uma consulta com a reserva original intacta. Depois de remover a falha, a mesma solicitação deve retornar `201` e aparecer na consulta.

| Cenário | Ponto de injeção e mecanismo | Resultado observado |
| --- | --- | --- |
| Falha na consulta de disponibilidade | Substituição temporária da função de consulta com `unittest.mock` para lançar `sqlite3.OperationalError`. | A API retornou `503`. A exceção apareceu no log do servidor e a consulta retornou apenas a reserva original. Após remover o mock, a tentativa retornou `201`. |
| Falha depois da inserção e antes do commit | Trigger de teste SQLite do tipo `AFTER INSERT` com `RAISE(FAIL)`. A inserção é tentada dentro da transação, que precisa desfazer a escrita ao receber o erro. | A API retornou `503`. O rollback preservou a reserva anterior e o horário ficou disponível. Após remover o trigger, a tentativa retornou `201`. |

Os dois testes passaram. O segundo verifica se há gravação parcial quando o erro acontece depois da inserção. A resposta ao cliente é genérica, e o log do servidor registra separadamente a causa. Veja o [código dos testes](../tests/test_fault_injection.py) e o [log das falhas](../evidencias/fault-injection.log).

Para ampliar a cobertura, testaríamos uma contenção real do bloqueio de escrita do SQLite. Também adicionaríamos uma métrica de falhas de persistência por operação para identificar recorrência e avaliar o tempo de recuperação.

## Desempenho

O k6 v2.4.0 executou dois experimentos sequenciais de 60 segundos com usuários virtuais constantes, sem pausas entre requisições de cada usuário. As duas medições usaram `GET /appointments`, HTTP local e a mesma instância do servidor Waitress com oito threads. O banco temporário foi preenchido com 100 agendamentos sintéticos. Uma sequência de cinco consultas aqueceu a rota antes de cada rodada. O hash SHA-256 da resposta foi conferido antes, entre e depois das medições. [Documentação do executor de usuários virtuais constantes](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-vus/)

| Métrica | A · 10 usuários | B · 30 usuários |
| --- | ---: | ---: |
| Duração configurada | 60 s | 60 s |
| Duração medida, incluindo o encerramento | 60,008 s | 60,058 s |
| Tempo médio de resposta | 23,38 ms | 75,42 ms |
| Tempo de resposta p95 | 32,60 ms | 95,48 ms |
| Requisições por segundo | 427,17 | 397,43 |
| Requisições | 25.634 | 23.869 |
| Taxa de erros | 0,00% | 0,00% |

### Interpretação

- **Latência.** Com 30 usuários, a média aumentou 52,05 ms e o p95 aumentou 62,88 ms. O p95 ficou 2,93 vezes maior.
- **Vazão.** A vazão caiu 6,96% mesmo com mais usuários tentando acessar o endpoint. Nesta medição, a fila de solicitações e a disputa por recursos são hipóteses para investigar. Seria preciso medir o processamento de cada etapa para identificar o gargalo.
- **Erros.** O k6 registrou zero erros nas 49.503 requisições dos dois experimentos.
- **Limites da medição.** Houve uma rodada por nível de carga em uma única máquina, compartilhada pelo servidor e pelo gerador de carga. Os resultados avaliam apenas a rota de leitura sobre uma base de 100 registros.

### Possíveis melhorias

1. Paginar a listagem para reduzir o volume de JSON por requisição em bases maiores.
2. Medir separadamente o tempo de consulta no SQLite, serialização do JSON e espera na fila do servidor. Usar esses dados para escolher a próxima otimização.
3. Repetir as medições em ordem alternada, com mais rodadas, um gerador em outra máquina e uma base maior. Incluir também a rota de criação para avaliar a escrita concorrente.

Consulte o [roteiro de execução](../scripts/desempenho.py), o [script k6](../scripts/carga.js), o [ambiente](../evidencias/ambiente.json), o [log integral](../evidencias/desempenho.log) e os resumos dos experimentos [A](../evidencias/experimento-A.json) e [B](../evidencias/experimento-B.json).
