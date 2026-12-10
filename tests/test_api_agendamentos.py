import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from agendafacil import banco
from tests.apoio import criar_cliente, dados_agendamento

HORARIO = "2030-05-11T09:00:00-03:00"


class TesteApiAgendamentos(unittest.TestCase):
    def setUp(self):
        diretorio = self.enterContext(TemporaryDirectory())
        self.caminho = Path(diretorio) / "api.sqlite3"
        self.cliente = criar_cliente(self.caminho)

    def reservar(self, inicio=HORARIO, servico_id=1):
        resposta = self.cliente.post("/appointments", json=dados_agendamento(inicio, servico_id))
        self.assertEqual(resposta.status_code, 201, resposta.get_json())
        return resposta.get_json()

    def test_reserva_confirmada_nasce_ativa(self):
        self.assertEqual(self.reservar()["status"], "ativo")

    def test_obter_agendamento_existente(self):
        reserva = self.reservar()
        resposta = self.cliente.get(f"/appointments/{reserva['id']}")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json(), reserva)

    def test_obter_agendamento_inexistente(self):
        resposta = self.cliente.get("/appointments/99")
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(resposta.get_json()["codigo"], "AGENDAMENTO_INEXISTENTE")

    def test_ids_fora_do_intervalo_do_sqlite_retornam_404(self):
        for id_invalido in (0, 2**63):
            with self.subTest(id=id_invalido):
                consulta = self.cliente.get(f"/appointments/{id_invalido}")
                cancelamento = self.cliente.patch(f"/appointments/{id_invalido}/cancel")
                self.assertEqual(consulta.status_code, 404)
                self.assertEqual(cancelamento.status_code, 404)
                self.assertEqual(cancelamento.get_json()["codigo"], "AGENDAMENTO_INEXISTENTE")

    def test_cancelar_atualiza_o_status_e_mantem_o_registro(self):
        reserva = self.reservar()
        resposta = self.cliente.patch(f"/appointments/{reserva['id']}/cancel")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json(), {**reserva, "status": "cancelado"})
        lista = self.cliente.get("/appointments").get_json()
        self.assertEqual(lista, [{**reserva, "status": "cancelado"}])

    def test_cancelar_duas_vezes_retorna_409(self):
        reserva = self.reservar()
        self.cliente.patch(f"/appointments/{reserva['id']}/cancel")
        segunda = self.cliente.patch(f"/appointments/{reserva['id']}/cancel")
        self.assertEqual(segunda.status_code, 409)
        self.assertEqual(segunda.get_json()["codigo"], "AGENDAMENTO_JA_CANCELADO")

    def test_cancelar_inexistente_retorna_404(self):
        resposta = self.cliente.patch("/appointments/99/cancel")
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(resposta.get_json()["codigo"], "AGENDAMENTO_INEXISTENTE")

    def test_cancelamento_libera_o_horario(self):
        reserva = self.reservar()
        conflito = self.cliente.post("/appointments", json=dados_agendamento(HORARIO))
        self.assertEqual(conflito.status_code, 409)
        self.cliente.patch(f"/appointments/{reserva['id']}/cancel")
        nova = self.cliente.post("/appointments", json=dados_agendamento(HORARIO))
        self.assertEqual(nova.status_code, 201)

    def test_banco_anterior_sem_status_e_migrado(self):
        diretorio = self.enterContext(TemporaryDirectory())
        caminho = Path(diretorio) / "antigo.sqlite3"
        with closing(sqlite3.connect(caminho)) as conexao, conexao:
            conexao.executescript("""
                CREATE TABLE servicos (
                    id INTEGER PRIMARY KEY, nome TEXT NOT NULL, descricao TEXT NOT NULL,
                    preco_centavos INTEGER NOT NULL, duracao_min INTEGER NOT NULL);
                CREATE TABLE agendamentos (
                    id INTEGER PRIMARY KEY, cliente_nome TEXT NOT NULL,
                    cliente_contato TEXT NOT NULL, servico_id INTEGER NOT NULL,
                    inicio TEXT NOT NULL, fim TEXT NOT NULL, CHECK (inicio < fim));
                INSERT INTO agendamentos VALUES
                    (1, 'Ana', 'ana@example.com', 1,
                     '2030-05-11T12:00:00.000000+00:00', '2030-05-11T12:30:00.000000+00:00');
            """)
            conexao.executemany(
                "INSERT INTO servicos VALUES (?, ?, ?, ?, ?)", banco.SERVICOS_INICIAIS
            )
        cliente = criar_cliente(caminho)
        lista = cliente.get("/appointments").get_json()
        self.assertEqual([item["status"] for item in lista], ["ativo"])
        self.assertEqual(cliente.patch("/appointments/1/cancel").status_code, 200)


if __name__ == "__main__":
    unittest.main()
