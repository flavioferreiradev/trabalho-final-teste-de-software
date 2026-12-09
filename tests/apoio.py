from datetime import datetime, timezone

from agendafacil import criar_app


def criar_cliente(caminho):
    agora = datetime(2030, 5, 10, 12, tzinfo=timezone.utc)
    return criar_app(caminho, relogio=lambda: agora).test_client()


def dados_agendamento(inicio, servico_id=1):
    return {
        "cliente_nome": "Cliente de teste",
        "cliente_contato": "teste@example.com",
        "servico_id": servico_id,
        "inicio": inicio,
    }
