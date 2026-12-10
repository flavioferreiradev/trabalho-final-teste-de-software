from behave import given, then, when


@given("que o agendamento {agendamento_id:d} foi cancelado")
def agendamento_cancelado(context, agendamento_id):
    resposta = context.cliente.patch(f"/appointments/{agendamento_id}/cancel")
    assert resposta.status_code == 200, resposta.get_json()


@when("cancelo o agendamento {agendamento_id:d}")
def cancelar_agendamento(context, agendamento_id):
    context.resposta = context.cliente.patch(f"/appointments/{agendamento_id}/cancel")


@then("a API confirma o cancelamento com HTTP {status:d}")
def confirmar_cancelamento(context, status):
    assert context.resposta.status_code == status, context.resposta.get_json()


@then('o agendamento {agendamento_id:d} está com status "{status}"')
def verificar_status(context, agendamento_id, status):
    resposta = context.cliente.get(f"/appointments/{agendamento_id}")
    assert resposta.status_code == 200, resposta.get_json()
    assert resposta.get_json()["status"] == status, resposta.get_json()
