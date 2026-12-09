import http from 'k6/http';

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: ['avg', 'p(95)'],
  scenarios: {
    consulta: {
      executor: 'constant-vus',
      vus: Number(__ENV.USUARIOS),
      duration: __ENV.DURACAO,
      gracefulStop: '5s',
    },
  },
};

const somenteOk = http.expectedStatuses(200);

export default function () {
  http.get(`${__ENV.BASE_URL}/appointments`, {
    responseCallback: somenteOk,
    timeout: '3s',
  });
}

export function handleSummary(dados) {
  const metricas = dados.metrics;
  const latencia = metricas.http_req_duration.values;
  const requisicoes = metricas.http_reqs.values;
  const falhas = metricas.http_req_failed.values;
  const resumo = {
    endpoint: 'GET /appointments',
    usuarios_virtuais: Number(__ENV.USUARIOS),
    duracao_configurada: __ENV.DURACAO,
    duracao_medida_s: dados.state.testRunDurationMs / 1000,
    requisicoes: requisicoes.count,
    media_ms: latencia.avg,
    p95_ms: latencia['p(95)'],
    requisicoes_por_segundo: requisicoes.rate,
    erros: falhas.passes,
    taxa_de_erros_pct: falhas.rate * 100,
  };
  const json = JSON.stringify(resumo, null, 2) + '\n';
  return { stdout: json, [__ENV.RESUMO]: json };
}
