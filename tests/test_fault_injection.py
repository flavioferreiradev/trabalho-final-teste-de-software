import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agendafacil import banco
from tests.apoio import criar_cliente, dados_agendamento


class TesteInjecaoDeFalhas(unittest.TestCase):
    def setUp(self):
        diretorio = self.enterContext(TemporaryDirectory())
        self.caminho = Path(diretorio) / "falhas.sqlite3"
        self.cliente = criar_cliente(self.caminho)
        existente = self.cliente.post(
            "/appointments", json=dados_agendamento("2030-05-11T09:00:00-03:00")
        )
        self.assertEqual(existente.status_code, 201)
        self.estado_original = [existente.get_json()]
        self.nova_reserva = dados_agendamento("2030-05-11T11:00:00-03:00")

    def verificar_falha(self, resposta, log, causa):
        self.assertEqual(resposta.status_code, 503)
        corpo = resposta.get_json()
        self.assertEqual(corpo["codigo"], "PERSISTENCIA_INDISPONIVEL")
        self.assertNotIn(causa, corpo["mensagem"])
        self.assertIn(causa, log.output[0])

        consulta = self.cliente.get("/appointments")
        self.assertEqual(consulta.status_code, 200)
        self.assertEqual(consulta.get_json(), self.estado_original)
        print(f"  Falha observada no servidor: {log.output[0].splitlines()[-1]}", flush=True)
        print(f"  HTTP {resposta.status_code} | {corpo['codigo']}", flush=True)
        print(f"  Banco após a falha: {len(consulta.get_json())} registro original preservado.",
              flush=True)

    def verificar_recuperacao(self):
        resposta = self.cliente.post("/appointments", json=self.nova_reserva)
        self.assertEqual(resposta.status_code, 201)
        consulta = self.cliente.get("/appointments")
        self.assertEqual(consulta.status_code, 200)
        self.assertEqual(consulta.get_json(), self.estado_original + [resposta.get_json()])
        print(f"  Nova tentativa após retirar a falha: HTTP {resposta.status_code} | "
              f"{len(consulta.get_json())} registros.", flush=True)

    def test_falha_na_consulta_de_disponibilidade(self):
        causa = "falha simulada na consulta de disponibilidade"
        with self.assertLogs(self.cliente.application.logger, "ERROR") as log:
            with patch.object(banco, "existe_conflito", side_effect=sqlite3.OperationalError(causa)):
                resposta = self.cliente.post("/appointments", json=self.nova_reserva)

        self.verificar_falha(resposta, log, causa)
        self.verificar_recuperacao()

    def test_falha_apos_insercao_antes_do_commit(self):
        causa = "falha simulada apos a insercao"
        with closing(banco.conectar(self.caminho)) as conexao, conexao:
            # RAISE(FAIL) preserva o efeito da instrução até o rollback da transação.
            conexao.execute("""
                CREATE TRIGGER falha_apos_insercao AFTER INSERT ON agendamentos
                BEGIN
                    SELECT RAISE(FAIL, 'falha simulada apos a insercao');
                END
            """)

        with self.assertLogs(self.cliente.application.logger, "ERROR") as log:
            resposta = self.cliente.post("/appointments", json=self.nova_reserva)

        self.verificar_falha(resposta, log, causa)
        with closing(banco.conectar(self.caminho)) as conexao, conexao:
            conexao.execute("DROP TRIGGER falha_apos_insercao")
        self.verificar_recuperacao()
