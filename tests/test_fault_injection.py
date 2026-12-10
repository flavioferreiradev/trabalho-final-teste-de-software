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
        self.id_existente = existente.get_json()["id"]
        self.nova_reserva = dados_agendamento("2030-05-11T11:00:00-03:00")

    def verificar_falha(self, resposta, log, causa, status=503, codigo="PERSISTENCIA_INDISPONIVEL"):
        self.assertEqual(resposta.status_code, status)
        corpo = resposta.get_json()
        self.assertEqual(corpo["codigo"], codigo)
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

        self.verificar_falha(resposta, log, causa, 500, "ERRO_INTERNO")
        with closing(banco.conectar(self.caminho)) as conexao, conexao:
            conexao.execute("DROP TRIGGER falha_apos_insercao")
        self.verificar_recuperacao()

    def verificar_recuperacao_apos_cancelamento(self):
        resposta = self.cliente.post(
            "/appointments", json=dados_agendamento("2030-05-11T09:00:00-03:00")
        )
        self.assertEqual(resposta.status_code, 201)
        print(f"  Cancelamento refeito sem a falha: horário liberado, nova reserva HTTP "
              f"{resposta.status_code}.", flush=True)

    def test_falha_na_atualizacao_do_status_do_cancelamento(self):
        causa = "falha simulada na atualizacao do status"
        with closing(banco.conectar(self.caminho)) as conexao, conexao:
            conexao.execute("""
                CREATE TRIGGER falha_no_cancelamento BEFORE UPDATE OF status ON agendamentos
                BEGIN
                    SELECT RAISE(FAIL, 'falha simulada na atualizacao do status');
                END
            """)

        with self.assertLogs(self.cliente.application.logger, "ERROR") as log:
            resposta = self.cliente.patch(f"/appointments/{self.id_existente}/cancel")

        self.verificar_falha(resposta, log, causa, 500, "ERRO_INTERNO")
        mesmo_horario = self.cliente.post(
            "/appointments", json=dados_agendamento("2030-05-11T09:00:00-03:00")
        )
        self.assertEqual(mesmo_horario.status_code, 409)
        print("  Horário original continua ocupado: nova reserva no mesmo horário -> HTTP 409.",
              flush=True)

        with closing(banco.conectar(self.caminho)) as conexao, conexao:
            conexao.execute("DROP TRIGGER falha_no_cancelamento")
        cancelamento = self.cliente.patch(f"/appointments/{self.id_existente}/cancel")
        self.assertEqual(cancelamento.status_code, 200)
        self.assertEqual(cancelamento.get_json()["status"], "cancelado")
        self.verificar_recuperacao_apos_cancelamento()

    def test_contencao_no_bloqueio_de_escrita(self):
        causa = "database is locked"
        conectar_original = banco.conectar

        def conectar_sem_espera(caminho):
            conexao = conectar_original(caminho)
            conexao.execute("PRAGMA busy_timeout = 50")
            return conexao

        with closing(conectar_original(self.caminho)) as bloqueio:
            bloqueio.execute("BEGIN IMMEDIATE")
            with patch.object(banco, "conectar", side_effect=conectar_sem_espera):
                with self.assertLogs(self.cliente.application.logger, "ERROR") as log:
                    resposta = self.cliente.post("/appointments", json=self.nova_reserva)
            bloqueio.rollback()

        self.verificar_falha(resposta, log, causa)
        self.assertEqual(resposta.headers["Retry-After"], "1")
        self.verificar_recuperacao()

    def test_falha_de_acesso_ao_banco_na_disponibilidade(self):
        causa = "falha simulada no acesso ao banco"
        consulta = {
            "servico_id": 1,
            "de": "2030-05-11T08:00:00-03:00",
            "ate": "2030-05-11T12:00:00-03:00",
        }
        with self.assertLogs(self.cliente.application.logger, "ERROR") as log:
            with patch.object(banco, "conectar", side_effect=sqlite3.OperationalError(causa)):
                resposta = self.cliente.get("/appointments/availability", query_string=consulta)

        self.verificar_falha(resposta, log, causa)
        recuperada = self.cliente.get("/appointments/availability", query_string=consulta)
        self.assertEqual(recuperada.status_code, 200)
        # 8 horários de 30 min na janela, menos o ocupado pela reserva das 09:00.
        self.assertEqual(len(recuperada.get_json()["horarios"]), 7)
        print(f"  Consulta após retirar a falha: HTTP {recuperada.status_code} | "
              f"{len(recuperada.get_json()['horarios'])} horários livres.", flush=True)
