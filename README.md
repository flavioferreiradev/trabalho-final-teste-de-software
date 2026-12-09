# AgendaFácil

API REST de agendamento de serviços desenvolvida para o trabalho final de Teste de Software. O projeto usa Python 3.12, Flask, SQLite e Waitress. A avaliação inclui Behave para BDD, `unittest` para injeção de falhas e Grafana k6 para desempenho.

## Escopo e regras de negócio

| Requisito | Comportamento | Endpoint |
| --- | --- | --- |
| RF01 | Listar serviços com nome, descrição, preço em centavos e duração em minutos. | `GET /services` |
| RF02 | Criar uma reserva com nome e contato do cliente, serviço e horário. | `POST /appointments` |
| RF03 | Listar as reservas persistidas com seus horários de início e fim. | `GET /appointments` |
| RF05 | Impedir que horários se sobreponham, considerando a duração dos serviços. | Validação no `POST /appointments` |

- **RN01 e RN02.** O cliente informa nome e contato. O serviço precisa existir no catálogo. A primeira execução cadastra dois serviços de exemplo.
- **RN03.** O início deve ser informado com fuso horário e estar no presente ou no futuro. A API normaliza início e fim para UTC.
- **RN04.** Todos os serviços compartilham uma agenda. Uma reserva ocupa o intervalo do início até o fim, com o fim disponível para a próxima reserva. A verificação de sobreposição e a gravação usam a mesma transação SQLite.
- **RN07.** A API só responde `201` depois de validar a solicitação e confirmar a transação.

## Instalação e execução

Na raiz do repositório, crie um ambiente com Python 3.12 e instale as dependências.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m agendafacil
```

O servidor inicia em `127.0.0.1:8000` e mantém os dados em `dados/agendafacil.sqlite3`. As opções `--banco` e `--porta` permitem escolher um arquivo e uma porta diferentes.

Em outro terminal, consulte o catálogo, crie uma reserva com um horário futuro e consulte as reservas.

```sh
curl -i http://127.0.0.1:8000/services

curl -i -X POST http://127.0.0.1:8000/appointments \
  -H 'Content-Type: application/json' \
  -d '{
    "cliente_nome": "Cliente de exemplo",
    "cliente_contato": "cliente@example.com",
    "servico_id": 1,
    "inicio": "2035-06-01T09:00:00-03:00"
  }'

curl -i http://127.0.0.1:8000/appointments
```

O `POST` retorna `201` com a reserva confirmada, `400` para entrada inválida, `404` para serviço inexistente, `409` para horário indisponível e `503` quando ocorre uma falha de persistência. Os erros retornam um JSON com `codigo` e `mensagem`.

Também é possível executar o roteiro automatizado da demonstração. Ele inicia o servidor com um banco descartável, consulta serviços, cria uma reserva, tenta uma sobreposição e confirma o estado final.

```sh
python -m scripts.demonstracao
```

## Executar os testes

Execute os comandos na raiz do repositório, com o ambiente virtual ativado. Os testes BDD e de falhas criam um banco separado em cada cenário.

```sh
python -m behave --no-color --format plain
python -m unittest -v tests.test_fault_injection
```

Para os testes de desempenho, instale o [Grafana k6](https://grafana.com/docs/k6/latest/set-up/install-k6/) e confirme que o comando `k6` está disponível no terminal. O roteiro inicia sua própria API local, carrega 100 reservas sintéticas e roda os experimentos A e B em sequência.

```sh
python -m scripts.desempenho --saida .execucao/desempenho
```

Cada rodada dura 60 segundos com usuários simultâneos constantes. O runner salva as métricas de A e B em JSON. As execuções entregues estão preservadas em [evidencias/](evidencias/).

## Entregáveis

| Item | Local no repositório |
| --- | --- |
| Código da API e persistência | [agendafacil/](agendafacil/) |
| Especificação e automação BDD | [features/](features/) |
| Testes de injeção de falhas | [tests/test_fault_injection.py](tests/test_fault_injection.py) |
| Roteiros de execução e teste de carga | [scripts/](scripts/) |
| Evidências originais e métricas | [evidencias/](evidencias/) |
| Análise e propostas de melhoria | [Relatório de testes](docs/relatorio.md) |
| Conferência com os itens do enunciado | [Checklist de entrega](docs/checklist.md) |
| Vídeo demonstrativo | [AgendaFácil](video/AgendaFacil-demonstracao.mp4) |
