import subprocess
import sys
from contextlib import contextmanager
from urllib.error import HTTPError
from urllib.request import Request, urlopen


@contextmanager
def servidor(banco):
    comando = [sys.executable, "-u", "-m", "agendafacil", "--banco", str(banco), "--porta", "0"]
    with subprocess.Popen(comando, stdout=subprocess.PIPE, text=True) as processo:
        try:
            linha = processo.stdout.readline().strip()
            prefixo = "AgendaFácil disponível em "
            if not linha.startswith(prefixo):
                raise RuntimeError("O servidor AgendaFácil não iniciou.")
            print(linha, flush=True)
            yield linha.removeprefix(prefixo)
        finally:
            if processo.poll() is None:
                processo.terminate()
                try:
                    processo.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    processo.kill()
                    processo.wait()


def requisicao(url, metodo="GET", dados=None):
    envio = Request(url, data=dados, method=metodo, headers={"Content-Type": "application/json"})
    try:
        with urlopen(envio, timeout=5) as resposta:
            return resposta.status, resposta.read()
    except HTTPError as resposta:
        with resposta:
            return resposta.code, resposta.read()
