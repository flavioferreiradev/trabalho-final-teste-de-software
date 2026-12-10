import re
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from . import banco


DATA_COM_FUSO = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-5][0-9])"
)


class RegraDeNegocio(Exception):
    def __init__(self, codigo, mensagem, status=400):
        super().__init__(mensagem)
        self.codigo = codigo
        self.status = status


LIMITE_ID = 2**63 - 1
JANELA_MAXIMA = timedelta(days=7)


def exigir_id_valido(agendamento_id):
    if not 1 <= agendamento_id <= LIMITE_ID:
        raise RegraDeNegocio("AGENDAMENTO_INEXISTENTE", "Agendamento não encontrado.", 404)


def ler_data(valor, nome):
    if not isinstance(valor, str) or not DATA_COM_FUSO.fullmatch(valor):
        raise RegraDeNegocio(
            "DATA_INVALIDA", f"Informe {nome} no formato ISO 8601 com fuso horário."
        )
    try:
        return datetime.fromisoformat(valor).astimezone(timezone.utc)
    except (ValueError, OverflowError) as erro:
        raise RegraDeNegocio("DATA_INVALIDA", "Informe uma data e hora válidas.") from erro


def validar_consulta_disponibilidade(parametros):
    texto = parametros.get("servico_id", "")
    if not (
        texto.isascii() and texto.isdigit() and len(texto) <= 19 and 1 <= int(texto) <= LIMITE_ID
    ):
        raise RegraDeNegocio("SERVICO_INVALIDO", "Informe um ID de serviço válido.")
    de = ler_data(parametros.get("de"), "de")
    ate = ler_data(parametros.get("ate"), "ate")
    if ate <= de:
        raise RegraDeNegocio("DATA_INVALIDA", "ate deve ser posterior a de.")
    if ate - de > JANELA_MAXIMA:
        raise RegraDeNegocio("DATA_INVALIDA", "A janela máxima de consulta é de 7 dias.")
    return {"servico_id": int(texto), "de": de, "ate": ate}


def validar_agendamento(dados, agora):
    if not isinstance(dados, dict):
        raise RegraDeNegocio("JSON_INVALIDO", "Envie um objeto JSON.")

    campos = {}
    for nome in ("cliente_nome", "cliente_contato"):
        valor = dados.get(nome)
        if not isinstance(valor, str) or not valor.strip():
            raise RegraDeNegocio("CAMPO_OBRIGATORIO", f"Informe {nome}.")
        campos[nome] = valor.strip()

    servico_id = dados.get("servico_id")
    if type(servico_id) is not int or not 1 <= servico_id <= 2**63 - 1:
        raise RegraDeNegocio("SERVICO_INVALIDO", "Informe um ID de serviço válido.")

    inicio = ler_data(dados.get("inicio"), "inicio")
    if inicio < agora:
        raise RegraDeNegocio("DATA_PASSADA", "Escolha um horário no futuro.")

    return {**campos, "servico_id": servico_id, "inicio": inicio}


def criar_app(caminho_banco, relogio=lambda: datetime.now(timezone.utc)):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    banco.inicializar(caminho_banco)

    @app.get("/services")
    def listar_servicos():
        return jsonify(banco.listar_servicos(caminho_banco))

    @app.get("/appointments")
    def listar_agendamentos():
        return jsonify(banco.listar_agendamentos(caminho_banco))

    @app.post("/appointments")
    def criar_agendamento():
        dados = validar_agendamento(request.get_json(), relogio())
        try:
            reserva = banco.reservar(caminho_banco, **dados)
        except banco.ServicoInexistente as erro:
            raise RegraDeNegocio("SERVICO_INEXISTENTE", "Serviço não cadastrado.", 404) from erro
        except banco.HorarioOcupado as erro:
            raise RegraDeNegocio("HORARIO_OCUPADO", "Horário indisponível.", 409) from erro
        except OverflowError as erro:
            raise RegraDeNegocio("DATA_INVALIDA", "O fim da reserva excede a data máxima.") from erro
        return jsonify(reserva), 201

    @app.get("/appointments/availability")
    def consultar_disponibilidade():
        consulta = validar_consulta_disponibilidade(request.args)
        try:
            horarios = banco.horarios_livres(caminho_banco, agora=relogio(), **consulta)
        except banco.ServicoInexistente as erro:
            raise RegraDeNegocio("SERVICO_INEXISTENTE", "Serviço não cadastrado.", 404) from erro
        return jsonify(servico_id=consulta["servico_id"], horarios=horarios)

    @app.get("/appointments/<int:agendamento_id>")
    def obter_agendamento(agendamento_id):
        exigir_id_valido(agendamento_id)
        agendamento = banco.buscar_agendamento(caminho_banco, agendamento_id)
        if agendamento is None:
            raise RegraDeNegocio("AGENDAMENTO_INEXISTENTE", "Agendamento não encontrado.", 404)
        return jsonify(agendamento)

    @app.patch("/appointments/<int:agendamento_id>/cancel")
    def cancelar_agendamento(agendamento_id):
        exigir_id_valido(agendamento_id)
        try:
            agendamento = banco.cancelar(caminho_banco, agendamento_id)
        except banco.AgendamentoInexistente as erro:
            raise RegraDeNegocio(
                "AGENDAMENTO_INEXISTENTE", "Agendamento não encontrado.", 404
            ) from erro
        except banco.AgendamentoJaCancelado as erro:
            raise RegraDeNegocio(
                "AGENDAMENTO_JA_CANCELADO", "O agendamento já está cancelado.", 409
            ) from erro
        return jsonify(agendamento)

    @app.errorhandler(RegraDeNegocio)
    def erro_de_negocio(erro):
        return jsonify(codigo=erro.codigo, mensagem=str(erro)), erro.status

    @app.errorhandler(sqlite3.OperationalError)
    def erro_de_banco_indisponivel(erro):
        app.logger.error("Falha de persistência", exc_info=erro)
        resposta = jsonify(
            codigo="PERSISTENCIA_INDISPONIVEL",
            mensagem="Operação indisponível no momento.",
        )
        resposta.status_code = 503
        resposta.headers["Retry-After"] = "1"
        return resposta

    @app.errorhandler(sqlite3.Error)
    def erro_interno_de_banco(erro):
        app.logger.error("Falha inesperada de persistência", exc_info=erro)
        return jsonify(
            codigo="ERRO_INTERNO",
            mensagem="Erro interno ao processar a solicitação.",
        ), 500

    @app.errorhandler(HTTPException)
    def erro_http(erro):
        resposta = erro.get_response()
        resposta.set_data(app.json.dumps({
            "codigo": f"HTTP_{erro.code}",
            "mensagem": erro.name,
        }))
        resposta.mimetype = "application/json"
        return resposta

    return app
