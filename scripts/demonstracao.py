import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from .execucao import requisicao, servidor


def mostrar(base, metodo, endpoint, esperado, dados=None):
    print(f"\n{metodo} {endpoint}")
    if dados is not None:
        print(json.dumps(dados, ensure_ascii=False))
    envio = json.dumps(dados).encode() if dados is not None else None
    status, corpo = requisicao(f"{base}{endpoint}", metodo, envio)
    resultado = json.loads(corpo)
    print(f"HTTP {status}")
    print(json.dumps(resultado, indent=2, ensure_ascii=False))
    if status != esperado:
        raise RuntimeError(f"HTTP esperado {esperado}, observado {status}.")
    return resultado


def main():
    with TemporaryDirectory() as pasta:
        with servidor(Path(pasta) / "demonstracao.sqlite3") as base:
            servicos = mostrar(base, "GET", "/services", 200)
            servico = servicos[1]
            inicio = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
                hour=15, minute=0, second=0, microsecond=0
            )
            dados = {
                "cliente_nome": "Cliente de exemplo",
                "cliente_contato": "cliente@example.com",
                "servico_id": servico["id"],
                "inicio": inicio.isoformat(),
            }
            reserva = mostrar(base, "POST", "/appointments", 201, dados)
            conflito = {**dados, "inicio": (inicio + timedelta(minutes=30)).isoformat()}
            erro = mostrar(base, "POST", "/appointments", 409, conflito)

            consulta = "/appointments/availability?" + urlencode({
                "servico_id": servico["id"],
                "de": (inicio - timedelta(hours=1)).isoformat(),
                "ate": (inicio + timedelta(hours=2)).isoformat(),
            })
            antes = mostrar(base, "GET", consulta, 200)
            cancelada = mostrar(base, "PATCH", f"/appointments/{reserva['id']}/cancel", 200)
            repetido = mostrar(base, "PATCH", f"/appointments/{reserva['id']}/cancel", 409)
            depois = mostrar(base, "GET", consulta, 200)
            detalhe = mostrar(base, "GET", f"/appointments/{reserva['id']}", 200)
            reservas = mostrar(base, "GET", "/appointments", 200)

            livres_antes = [h["inicio"] for h in antes["horarios"]]
            livres_depois = [h["inicio"] for h in depois["horarios"]]
            if (
                erro["codigo"] != "HORARIO_OCUPADO"
                or repetido["codigo"] != "AGENDAMENTO_JA_CANCELADO"
                or reserva["inicio"] in livres_antes
                or reserva["inicio"] not in livres_depois
                or cancelada["status"] != "cancelado"
                or detalhe != cancelada
                or reservas != [cancelada]
            ):
                raise RuntimeError("A resposta ou o estado final da reserva divergiu do esperado.")


if __name__ == "__main__":
    main()
