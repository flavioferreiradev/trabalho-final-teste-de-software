from datetime import datetime

from behave import then, when


def inicios_livres(context):
    horarios = context.resposta.get_json()["horarios"]
    return {datetime.fromisoformat(horario["inicio"]) for horario in horarios}


@when('consulto a disponibilidade do serviço {servico_id:d} de "{de}" até "{ate}"')
def consultar_disponibilidade(context, servico_id, de, ate):
    context.resposta = context.cliente.get(
        "/appointments/availability",
        query_string={"servico_id": servico_id, "de": de, "ate": ate},
    )


@then("a API responde com HTTP {status:d} e {quantidade:d} horário livre")
@then("a API responde com HTTP {status:d} e {quantidade:d} horários livres")
def verificar_quantidade(context, status, quantidade):
    assert context.resposta.status_code == status, context.resposta.get_json()
    horarios = context.resposta.get_json()["horarios"]
    assert len(horarios) == quantidade, horarios


@then('o horário "{inicio}" está disponível')
def horario_disponivel(context, inicio):
    assert datetime.fromisoformat(inicio) in inicios_livres(context), context.resposta.get_json()


@then('o horário "{inicio}" não está disponível')
def horario_indisponivel(context, inicio):
    assert datetime.fromisoformat(inicio) not in inicios_livres(context), context.resposta.get_json()
