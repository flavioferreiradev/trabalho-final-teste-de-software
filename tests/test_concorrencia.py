import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from agendafacil import banco
from tests.apoio import criar_cliente, dados_agendamento

RESERVAS_SIMULTANEAS = 20


class TesteConcorrencia(unittest.TestCase):
    """Garante que a verificação de conflito e a gravação são atômicas (RN04, RN05)."""

    def setUp(self):
        diretorio = self.enterContext(TemporaryDirectory())
        self.caminho = Path(diretorio) / "concorrencia.sqlite3"
        self.app = criar_cliente(self.caminho).application

    def disparar(self, acoes):
        """Executa cada ação em uma thread, liberadas juntas por uma barreira."""
        barreira = Barrier(len(acoes))

        def executar(acao):
            cliente = self.app.test_client()
            barreira.wait()
            return acao(cliente)

        with ThreadPoolExecutor(max_workers=len(acoes)) as pool:
            return [futuro.result() for futuro in [pool.submit(executar, a) for a in acoes]]

    def reservar(self, inicio, servico_id=1):
        return lambda cliente: cliente.post(
            "/appointments", json=dados_agendamento(inicio, servico_id)
        )

    def consultar(self, sql):
        with closing(banco.conectar(self.caminho)) as conexao:
            return conexao.execute(sql).fetchone()[0]

    def sobreposicoes_ativas(self):
        return self.consultar("""
            SELECT COUNT(*) FROM agendamentos a JOIN agendamentos b
              ON a.id < b.id AND a.status = 'ativo' AND b.status = 'ativo'
             AND a.inicio < b.fim AND a.fim > b.inicio
        """)

    def test_mesmo_horario_aceita_apenas_uma_reserva(self):
        respostas = self.disparar(
            [self.reservar("2030-05-11T09:00:00-03:00") for _ in range(RESERVAS_SIMULTANEAS)]
        )
        codigos = sorted(resposta.status_code for resposta in respostas)
        self.assertEqual(codigos, [201] + [409] * (RESERVAS_SIMULTANEAS - 1))
        self.assertEqual(self.consultar("SELECT COUNT(*) FROM agendamentos"), 1)

    def test_horarios_parcialmente_sobrepostos_aceitam_apenas_uma_reserva(self):
        base = datetime.fromisoformat("2030-05-11T09:00:00-03:00")
        # Serviço 2 dura 60 min; início a cada 5 min (de 0 a 55): todos se sobrepõem entre si.
        inicios = [(base + timedelta(minutes=5 * passo)).isoformat() for passo in range(12)]
        respostas = self.disparar([self.reservar(inicio, 2) for inicio in inicios])
        codigos = sorted(resposta.status_code for resposta in respostas)
        self.assertEqual(codigos, [201] + [409] * 11)
        self.assertEqual(self.sobreposicoes_ativas(), 0)

    def test_cancelamentos_simultaneos_do_mesmo_agendamento(self):
        criada = self.app.test_client().post(
            "/appointments", json=dados_agendamento("2030-05-11T09:00:00-03:00")
        )
        self.assertEqual(criada.status_code, 201)
        caminho = f"/appointments/{criada.get_json()['id']}/cancel"
        respostas = self.disparar([lambda cliente: cliente.patch(caminho)] * 10)
        codigos = sorted(resposta.status_code for resposta in respostas)
        self.assertEqual(codigos, [200] + [409] * 9)
        self.assertEqual(
            self.consultar("SELECT COUNT(*) FROM agendamentos WHERE status = 'cancelado'"), 1
        )


if __name__ == "__main__":
    unittest.main()
