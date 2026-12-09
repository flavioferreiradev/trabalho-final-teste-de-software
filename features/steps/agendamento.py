from behave import given, then, when

from tests.apoio import dados_agendamento


@given("que o serviço {servico_id:d} está no catálogo")
def tem_servico(context, servico_id):
    resposta = context.cliente.get("/services")
    assert resposta.status_code == 200, resposta.get_json()
    assert any(servico["id"] == servico_id for servico in resposta.get_json())


@given('que o serviço {servico_id:d} está reservado para "{inicio}"')
def tem_reserva(context, servico_id, inicio):
    resposta = context.cliente.post("/appointments", json=dados_agendamento(inicio, servico_id))
    assert resposta.status_code == 201, resposta.get_json()


@when('solicito o serviço {servico_id:d} para "{inicio}"')
def solicitar_reserva(context, servico_id, inicio):
    context.resposta = context.cliente.post(
        "/appointments", json=dados_agendamento(inicio, servico_id)
    )


@then("a API confirma a reserva com HTTP {status:d}")
def confirmar_reserva(context, status):
    assert context.resposta.status_code == status, context.resposta.get_json()


@then("a reserva confirmada aparece na consulta de agendamentos")
def consultar_reserva(context):
    resposta = context.cliente.get("/appointments")
    assert resposta.status_code == 200, resposta.get_json()
    assert resposta.get_json() == [context.resposta.get_json()]


@then('a API rejeita com HTTP {status:d} e código "{codigo}"')
def rejeitar_reserva(context, status, codigo):
    assert context.resposta.status_code == status, context.resposta.get_json()
    assert context.resposta.get_json()["codigo"] == codigo


@then("a consulta mostra {quantidade:d} agendamento")
@then("a consulta mostra {quantidade:d} agendamentos")
def verificar_total(context, quantidade):
    resposta = context.cliente.get("/appointments")
    assert resposta.status_code == 200, resposta.get_json()
    assert len(resposta.get_json()) == quantidade, resposta.get_json()
