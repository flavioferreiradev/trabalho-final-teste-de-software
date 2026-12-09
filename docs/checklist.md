# Checklist de entrega

Conferência dos requisitos do trabalho final de Teste de Software.

## Aplicação

- [x] API REST AgendaFácil com persistência em SQLite. [Código](../agendafacil/)
- [x] Quatro requisitos escolhidos e regras de negócio documentados. [RF01, RF02, RF03 e RF05](../README.md#escopo-e-regras-de-negócio)
- [x] Demonstração do catálogo, da criação, da consulta e do bloqueio de uma sobreposição. [Saída das requisições HTTP reais](../evidencias/api.log)

## Desafio 1 — BDD

- [x] Pelo menos três cenários em Dado, Quando, Então, incluindo sucesso, falha e regra de negócio. Foram entregues quatro. [Cenários](../features/agendamento.feature)
- [x] Código de automação e evidência de execução. Quatro cenários e 16 passos passaram. [Código dos passos](../features/steps/agendamento.py) · [Log](../evidencias/bdd.log)

## Desafio 2 — Injeção de falhas

- [x] Dois cenários automatizados com falhas distintas. Uma falha acontece ao consultar a disponibilidade e a outra depois da inserção, antes do commit. [Código](../tests/test_fault_injection.py)
- [x] Pontos de injeção, falhas, resultados esperados e observados, consistência do banco e propostas de melhoria. [Relatório](relatorio.md#injeção-de-falhas)
- [x] Evidência da resposta `503`, preservação dos dados e recuperação após remover a falha. Ambos os testes passaram. [Log](../evidencias/fault-injection.log)

## Desafio 3 — Desempenho

- [x] Dois experimentos de um minuto no mesmo endpoint e com a mesma base. Rodada A com 10 usuários virtuais e rodada B com 30. [Log](../evidencias/desempenho.log)
- [x] Scripts reproduzíveis e registro do ambiente. [k6](../scripts/carga.js) · [Runner](../scripts/desempenho.py) · [Ambiente](../evidencias/ambiente.json)
- [x] Média, p95, requisições por segundo e taxa de erros registradas para as duas rodadas. [Experimento A](../evidencias/experimento-A.json) · [Experimento B](../evidencias/experimento-B.json)
- [x] Comparação dos resultados, limitações e melhorias propostas. [Relatório](relatorio.md#desempenho)

## Entregáveis finais

- [x] Repositório Git com código, documentação, testes, scripts, resultados, evidências e instruções para reproduzir. [README](../README.md)
- [x] Vídeo com apresentação do sistema, demonstração das requisições e dos três desafios, comparação dos resultados e conclusão. A edição usa trechos das saídas reais com narração em português. [Vídeo demonstrativo](../video/AgendaFacil-demonstracao.mp4)
