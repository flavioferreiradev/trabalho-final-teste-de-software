# Checklist de entrega

Conferência dos requisitos do trabalho final de Teste de Software.

## Aplicação

- [x] API REST AgendaFácil com persistência em SQLite. [Código](../agendafacil/)
- [x] Cinco requisitos funcionais (RF01 a RF05) e sete regras de negócio (RN01 a RN07) implementados e documentados. [Escopo](../README.md#escopo-e-regras-de-negócio)
- [x] Demonstração do catálogo, da criação, do bloqueio de sobreposição, da disponibilidade, do cancelamento e da consulta. [Saída das requisições HTTP reais](../evidencias/api.log)

## Desafio 1 — BDD

- [x] Pelo menos três cenários em Dado, Quando, Então, incluindo sucesso, falha e regra de negócio. Foram entregues dez. [Cenários](../features/agendamento.feature)
- [x] Código de automação e evidência de execução. Dez cenários e 40 passos passaram. [Código dos passos](../features/steps/agendamento.py) · [Log](../evidencias/bdd.log)

## Desafio 2 — Injeção de falhas

- [x] Cinco cenários automatizados com falhas distintas: consulta de conflito, erro após a inserção, atualização do status no cancelamento, contenção real do bloqueio de escrita e acesso ao banco na disponibilidade. [Código](../tests/test_fault_injection.py)
- [x] Pontos de injeção, falhas, resultados esperados e observados, consistência do banco e propostas de melhoria. [Relatório](relatorio.md#injeção-de-falhas)
- [x] Evidência das respostas `503` e `500`, preservação dos dados e recuperação após remover a falha. Os cinco testes passaram. Teste de concorrência: [log](../evidencias/concorrencia.log). [Log](../evidencias/fault-injection.log)

## Desafio 3 — Desempenho

- [x] Dois experimentos de um minuto no mesmo endpoint e com a mesma base. Rodada A com 10 usuários virtuais e rodada B com 30. [Log](../evidencias/desempenho.log)
- [x] Scripts reproduzíveis e registro do ambiente. [k6](../scripts/carga.js) · [Runner](../scripts/desempenho.py) · [Ambiente](../evidencias/ambiente.json)
- [x] Média, p95, requisições por segundo e taxa de erros registradas para as duas rodadas. [Experimento A](../evidencias/experimento-A.json) · [Experimento B](../evidencias/experimento-B.json)
- [x] Comparação dos resultados, limitações e melhorias propostas. [Relatório](relatorio.md#desempenho)

## Entregáveis finais

- [x] Repositório Git com código, documentação, testes, scripts, resultados, evidências e instruções para reproduzir. [README](../README.md)
- [x] Vídeo com apresentação do sistema, BDD, injeção de falhas, desempenho e conclusão, com a aplicação e os testes em execução. [YouTube](https://youtu.be/veBbd4_xr7Q) · [Arquivo](../video/AgendaFacil-demonstracao.mp4)
