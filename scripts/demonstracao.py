import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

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
            inicio = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
                hour=15, minute=0, second=0, microsecond=0
            )
            dados = {
                "cliente_nome": "Cliente de exemplo",
                "cliente_contato": "cliente@example.com",
                "servico_id": servicos[1]["id"],
                "inicio": inicio.isoformat(),
            }
            reserva = mostrar(base, "POST", "/appointments", 201, dados)
            conflito = {**dados, "inicio": (inicio + timedelta(minutes=30)).isoformat()}
            erro = mostrar(base, "POST", "/appointments", 409, conflito)
            reservas = mostrar(base, "GET", "/appointments", 200)
            if erro["codigo"] != "HORARIO_OCUPADO" or reservas != [reserva]:
                raise RuntimeError("A resposta ou o estado final da reserva divergiu do esperado.")


if __name__ == "__main__":
    main()
