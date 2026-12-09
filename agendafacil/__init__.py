import re
import sqlite3
from datetime import datetime, timezone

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

    data = dados.get("inicio")
    if not isinstance(data, str) or not DATA_COM_FUSO.fullmatch(data):
        raise RegraDeNegocio(
            "DATA_INVALIDA", "Informe inicio no formato ISO 8601 com fuso horário."
        )
    try:
        inicio = datetime.fromisoformat(data).astimezone(timezone.utc)
    except (ValueError, OverflowError) as erro:
        raise RegraDeNegocio("DATA_INVALIDA", "Informe uma data e hora válidas.") from erro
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

    @app.errorhandler(RegraDeNegocio)
    def erro_de_negocio(erro):
        return jsonify(codigo=erro.codigo, mensagem=str(erro)), erro.status

    @app.errorhandler(sqlite3.Error)
    def erro_de_banco(erro):
        app.logger.error("Falha de persistência", exc_info=erro)
        return jsonify(
            codigo="PERSISTENCIA_INDISPONIVEL",
            mensagem="Operação indisponível no momento.",
        ), 503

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
