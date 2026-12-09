from pathlib import Path
from tempfile import TemporaryDirectory

from tests.apoio import criar_cliente


def before_scenario(context, scenario):
    diretorio = TemporaryDirectory()
    context.add_cleanup(diretorio.cleanup)
    context.cliente = criar_cliente(Path(diretorio.name) / "bdd.sqlite3")
