import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.apoio import criar_cliente, dados_agendamento

ROTA = "/appointments/availability"


class TesteApiDisponibilidade(unittest.TestCase):
    def setUp(self):
        diretorio = self.enterContext(TemporaryDirectory())
        self.cliente = criar_cliente(Path(diretorio) / "disponibilidade.sqlite3")

    def consultar(self, **parametros):
        return self.cliente.get(ROTA, query_string=parametros)

    def janela(self, servico_id=1, de="2030-05-11T09:00:00-03:00", ate="2030-05-11T11:00:00-03:00"):
        return self.consultar(servico_id=servico_id, de=de, ate=ate)

    def test_lista_os_horarios_livres_da_janela(self):
        resposta = self.janela()
        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.get_json()
        self.assertEqual(corpo["servico_id"], 1)
        self.assertEqual(
            [(h["inicio"], h["fim"]) for h in corpo["horarios"]],
            [
                ("2030-05-11T12:00:00.000000+00:00", "2030-05-11T12:30:00.000000+00:00"),
                ("2030-05-11T12:30:00.000000+00:00", "2030-05-11T13:00:00.000000+00:00"),
                ("2030-05-11T13:00:00.000000+00:00", "2030-05-11T13:30:00.000000+00:00"),
                ("2030-05-11T13:30:00.000000+00:00", "2030-05-11T14:00:00.000000+00:00"),
            ],
        )

    def test_reserva_ativa_remove_o_horario_sobreposto(self):
        reserva = self.cliente.post(
            "/appointments", json=dados_agendamento("2030-05-11T09:00:00-03:00", 2)
        )
        self.assertEqual(reserva.status_code, 201)
        horarios = self.janela().get_json()["horarios"]
        self.assertEqual([h["inicio"] for h in horarios],
                         ["2030-05-11T13:00:00.000000+00:00", "2030-05-11T13:30:00.000000+00:00"])

    def test_servico_inexistente(self):
        resposta = self.janela(servico_id=99)
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(resposta.get_json()["codigo"], "SERVICO_INEXISTENTE")

    def test_servico_invalido_ou_ausente(self):
        for valor in ("abc", "0", "", "-1", "1.5", "9" * 40):
            with self.subTest(servico_id=valor):
                resposta = self.janela(servico_id=valor)
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.get_json()["codigo"], "SERVICO_INVALIDO")
        sem_servico = self.consultar(de="2030-05-11T09:00:00-03:00", ate="2030-05-11T11:00:00-03:00")
        self.assertEqual(sem_servico.get_json()["codigo"], "SERVICO_INVALIDO")

    def test_parametros_de_data_invalidos(self):
        casos = {
            "sem de": dict(servico_id=1, ate="2030-05-11T11:00:00-03:00"),
            "sem ate": dict(servico_id=1, de="2030-05-11T09:00:00-03:00"),
            "sem fuso": dict(servico_id=1, de="2030-05-11T09:00:00", ate="2030-05-11T11:00:00-03:00"),
            "ate igual a de": dict(servico_id=1, de="2030-05-11T09:00:00-03:00",
                                   ate="2030-05-11T09:00:00-03:00"),
            "ate antes de de": dict(servico_id=1, de="2030-05-11T11:00:00-03:00",
                                    ate="2030-05-11T09:00:00-03:00"),
            "janela de 8 dias": dict(servico_id=1, de="2030-05-11T09:00:00-03:00",
                                     ate="2030-05-19T09:00:00-03:00"),
            "data impossivel": dict(servico_id=1, de="2030-02-30T09:00:00-03:00",
                                    ate="2030-05-11T11:00:00-03:00"),
        }
        for nome, parametros in casos.items():
            with self.subTest(caso=nome):
                resposta = self.consultar(**parametros)
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.get_json()["codigo"], "DATA_INVALIDA")

    def test_janela_de_sete_dias_e_aceita(self):
        resposta = self.janela(servico_id=2, de="2030-05-11T00:00:00Z", ate="2030-05-18T00:00:00Z")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(len(resposta.get_json()["horarios"]), 7 * 24)

    def test_nao_oferece_horarios_no_passado(self):
        # O relógio dos testes marca 2030-05-10T12:00Z; 12:00 ainda é válido (RN03).
        resposta = self.janela(de="2030-05-10T11:00:00Z", ate="2030-05-10T13:00:00Z")
        inicios = [h["inicio"] for h in resposta.get_json()["horarios"]]
        self.assertEqual(inicios, ["2030-05-10T12:00:00.000000+00:00",
                                   "2030-05-10T12:30:00.000000+00:00"])

    def test_janela_menor_que_a_duracao_retorna_lista_vazia(self):
        resposta = self.janela(servico_id=2, de="2030-05-11T09:00:00-03:00",
                               ate="2030-05-11T09:30:00-03:00")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json()["horarios"], [])

    def test_fim_do_calendario_nao_estoura(self):
        resposta = self.janela(de="9999-12-31T23:00:00Z", ate="9999-12-31T23:59:59Z")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(len(resposta.get_json()["horarios"]), 1)

    def test_consulta_nao_grava_nada(self):
        self.janela()
        self.assertEqual(self.cliente.get("/appointments").get_json(), [])


if __name__ == "__main__":
    unittest.main()
