import sqlite3
from contextlib import closing
from datetime import timedelta
from pathlib import Path


SERVICOS_INICIAIS = (
    (1, "Corte de cabelo", "Corte e finalização", 5000, 30),
    (2, "Massagem relaxante", "Sessão individual", 12000, 60),
)


class ServicoInexistente(Exception):
    pass


class HorarioOcupado(Exception):
    pass


class AgendamentoInexistente(Exception):
    pass


class AgendamentoJaCancelado(Exception):
    pass


def _iso(momento):
    return momento.isoformat(timespec="microseconds")


def conectar(caminho):
    conexao = sqlite3.connect(caminho, timeout=5)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


def inicializar(caminho):
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    with closing(conectar(caminho)) as conexao, conexao:
        conexao.execute("PRAGMA journal_mode = WAL")
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS servicos (
                id INTEGER PRIMARY KEY,
                nome TEXT NOT NULL,
                descricao TEXT NOT NULL,
                preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
                duracao_min INTEGER NOT NULL CHECK (duracao_min > 0)
            )
        """)
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS agendamentos (
                id INTEGER PRIMARY KEY,
                cliente_nome TEXT NOT NULL,
                cliente_contato TEXT NOT NULL,
                servico_id INTEGER NOT NULL REFERENCES servicos(id),
                inicio TEXT NOT NULL,
                fim TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ativo'
                    CHECK (status IN ('ativo', 'cancelado')),
                CHECK (inicio < fim)
            )
        """)
        colunas = {linha["name"] for linha in conexao.execute("PRAGMA table_info(agendamentos)")}
        if "status" not in colunas:
            conexao.execute("""
                ALTER TABLE agendamentos ADD COLUMN status TEXT NOT NULL DEFAULT 'ativo'
                    CHECK (status IN ('ativo', 'cancelado'))
            """)
        conexao.execute("""
            CREATE INDEX IF NOT EXISTS agendamentos_inicio
            ON agendamentos(inicio)
        """)
        conexao.executemany(
            "INSERT INTO servicos VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
            SERVICOS_INICIAIS,
        )


def listar_servicos(caminho):
    with closing(conectar(caminho)) as conexao:
        return [dict(linha) for linha in conexao.execute("SELECT * FROM servicos ORDER BY id")]


def listar_agendamentos(caminho):
    with closing(conectar(caminho)) as conexao:
        return [dict(linha) for linha in conexao.execute("SELECT * FROM agendamentos ORDER BY id")]


def existe_conflito(conexao, inicio, fim):
    return conexao.execute(
        "SELECT 1 FROM agendamentos WHERE status = 'ativo' AND inicio < ? AND fim > ? LIMIT 1",
        (fim, inicio),
    ).fetchone() is not None


def reservar(caminho, *, cliente_nome, cliente_contato, servico_id, inicio):
    with closing(conectar(caminho)) as conexao, conexao:
        # A leitura do horário e a escrita precisam disputar o mesmo bloqueio.
        conexao.execute("BEGIN IMMEDIATE")
        servico = conexao.execute(
            "SELECT duracao_min FROM servicos WHERE id = ?", (servico_id,)
        ).fetchone()
        if servico is None:
            raise ServicoInexistente()

        inicio_utc = _iso(inicio)
        fim_utc = _iso(inicio + timedelta(minutes=servico["duracao_min"]))
        if existe_conflito(conexao, inicio_utc, fim_utc):
            raise HorarioOcupado()

        cursor = conexao.execute(
            """INSERT INTO agendamentos
               (cliente_nome, cliente_contato, servico_id, inicio, fim)
               VALUES (?, ?, ?, ?, ?)""",
            (cliente_nome, cliente_contato, servico_id, inicio_utc, fim_utc),
        )
        return {
            "id": cursor.lastrowid,
            "cliente_nome": cliente_nome,
            "cliente_contato": cliente_contato,
            "servico_id": servico_id,
            "inicio": inicio_utc,
            "fim": fim_utc,
            "status": "ativo",
        }


def buscar_agendamento(caminho, agendamento_id):
    with closing(conectar(caminho)) as conexao:
        linha = conexao.execute(
            "SELECT * FROM agendamentos WHERE id = ?", (agendamento_id,)
        ).fetchone()
        return dict(linha) if linha is not None else None


def cancelar(caminho, agendamento_id):
    with closing(conectar(caminho)) as conexao, conexao:
        # Dois cancelamentos simultâneos precisam ser serializados (RN05).
        conexao.execute("BEGIN IMMEDIATE")
        linha = conexao.execute(
            "SELECT * FROM agendamentos WHERE id = ?", (agendamento_id,)
        ).fetchone()
        if linha is None:
            raise AgendamentoInexistente()
        if linha["status"] == "cancelado":
            raise AgendamentoJaCancelado()
        conexao.execute(
            "UPDATE agendamentos SET status = 'cancelado' WHERE id = ?", (agendamento_id,)
        )
        return {**dict(linha), "status": "cancelado"}


def horarios_livres(caminho, *, servico_id, de, ate, agora):
    """Horários livres em [de, ate], em passos iguais à duração do serviço."""
    with closing(conectar(caminho)) as conexao:
        servico = conexao.execute(
            "SELECT duracao_min FROM servicos WHERE id = ?", (servico_id,)
        ).fetchone()
        if servico is None:
            raise ServicoInexistente()

        duracao = timedelta(minutes=servico["duracao_min"])
        livres = []
        inicio = de
        while True:
            try:
                fim = inicio + duracao
            except OverflowError:
                break
            if fim > ate:
                break
            if inicio >= agora and not existe_conflito(conexao, _iso(inicio), _iso(fim)):
                livres.append({"inicio": _iso(inicio), "fim": _iso(fim)})
            inicio = fim
        return livres
