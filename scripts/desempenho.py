import argparse
import hashlib
import json
import os
import platform
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from agendafacil import banco

from .execucao import requisicao, servidor


TOTAL_AGENDAMENTOS = 100


def preparar_banco(caminho):
    banco.inicializar(caminho)
    inicio = datetime(2040, 6, 1, 12, tzinfo=timezone.utc)
    for indice in range(TOTAL_AGENDAMENTOS):
        banco.reservar(
            caminho,
            cliente_nome=f"Cliente sintético {indice + 1}",
            cliente_contato=f"cliente{indice + 1}@example.com",
            servico_id=1 + indice % 2,
            inicio=inicio + timedelta(hours=indice),
        )


def verificar_base(base):
    url = f"{base}/appointments"
    # A mesma sequência de aquecimento precede cada rodada medida.
    for _ in range(5):
        status, corpo = requisicao(url)
        if status != 200 or len(json.loads(corpo)) != TOTAL_AGENDAMENTOS:
            raise RuntimeError("A base sintética retornou uma resposta inesperada.")
    return len(corpo), hashlib.sha256(corpo).hexdigest()


def registrar_ambiente(k6, saida):
    versao_k6 = subprocess.check_output([k6, "version"], text=True).strip()
    ambiente = {
        "inicio": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds"),
        "sistema": platform.platform(),
        "cpus_logicas": os.cpu_count(),
        "python": platform.python_version(),
        "flask": version("flask"),
        "sqlite": sqlite3.sqlite_version,
        "waitress": version("waitress"),
        "threads_waitress": 8,
        "k6": versao_k6,
        "transporte": "HTTP local na mesma máquina",
        "endpoint": "GET /appointments",
        "registros": TOTAL_AGENDAMENTOS,
    }
    json_ambiente = json.dumps(ambiente, indent=2, ensure_ascii=False) + "\n"
    (saida / "ambiente.json").write_text(json_ambiente, encoding="utf-8")
    print(json_ambiente, end="", flush=True)


def executar(args):
    args.saida.mkdir(parents=True, exist_ok=True)
    registrar_ambiente(args.k6, args.saida)
    with TemporaryDirectory() as pasta:
        caminho = Path(pasta) / "carga.sqlite3"
        preparar_banco(caminho)
        with servidor(caminho) as base:
            tamanho, referencia = verificar_base(base)
            rodadas = (("A", 10), ("B", 30))
            for experimento, usuarios in rodadas:
                print(f"\nExperimento {experimento} | {usuarios} VUs | {args.duracao}",
                      flush=True)
                resumo = args.saida / f"experimento-{experimento}.json"
                comando = [
                    args.k6, "run", "--no-color", "--no-usage-report",
                    "-e", f"USUARIOS={usuarios}",
                    "-e", f"DURACAO={args.duracao}",
                    "-e", f"BASE_URL={base}",
                    "-e", f"RESUMO={resumo}",
                    "scripts/carga.js",
                ]
                subprocess.run(comando, check=True)
                if verificar_base(base) != (tamanho, referencia):
                    raise RuntimeError("A resposta da API mudou entre as rodadas.")
                print(f"Base conferida: {TOTAL_AGENDAMENTOS} registros, {tamanho} bytes, "
                      f"SHA-256 {referencia}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Experimentos A e B com k6.")
    parser.add_argument("--k6", default="k6", help="Executável do Grafana k6")
    parser.add_argument("--saida", default=Path("evidencias"), type=Path)
    parser.add_argument("--duracao", default="60s", help="Duração de cada rodada (padrão 60s)")
    executar(parser.parse_args())


if __name__ == "__main__":
    main()
