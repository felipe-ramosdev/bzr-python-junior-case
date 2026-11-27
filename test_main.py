import unittest
import tempfile
from hashlib import sha256
from pathlib import Path
from datetime import date
from decimal import Decimal
from main import (normalizar_valor, normalizar_cnj, normalizar_data, calcular_prazo,
                  prazo_apresentacao, carregar_json, identificar_duplicatas,
                  tratar_pagamentos, tratar_apresentacoes, conciliar, ler_cadastro, executar)


class TestCase(unittest.TestCase):
    def test_valor_brasileiro(self):
        self.assertEqual(normalizar_valor('2.500,50'), Decimal('2500.50'))

    def test_valor_decimal(self):
        self.assertEqual(normalizar_valor('2500.50'), Decimal('2500.50'))

    def test_valores_invalidos(self):
        for valor in (None, -200, 0, True, '1.2,50', '1.001', 'NaN'):
            with self.subTest(valor=valor):
                with self.assertRaises(ValueError):
                    normalizar_valor(valor)

    def test_cnj(self):
        self.assertEqual(normalizar_cnj('0023456-21.2020.8.26.0053'), '00234562120208260053')
        self.assertEqual(normalizar_cnj('00234562120208260053'), '00234562120208260053')
        with self.assertRaises(ValueError):
            normalizar_cnj('')

    def test_data(self):
        self.assertEqual(normalizar_data('10/04/2025'), date(2025, 4, 10))
        with self.assertRaises(ValueError):
            normalizar_data('31/02/2025')

    def test_limite_prazo(self):
        self.assertEqual(calcular_prazo(date(2025, 4, 2)), date(2026, 12, 31))
        self.assertEqual(calcular_prazo(date(2025, 4, 3)), date(2027, 12, 31))
        self.assertEqual(calcular_prazo(date(2024, 2, 29)), date(2025, 12, 31))

    def test_fuso(self):
        self.assertEqual(prazo_apresentacao('2025-04-03T01:00:00Z'), (date(2026, 12, 31), True))
        self.assertTrue(prazo_apresentacao('2025-04-02T23:30:00-03:00')[1])

    def test_duplicatas(self):
        auditoria = []
        eventos, incertos = identificar_duplicatas(carregar_json('pagamentos.json'), auditoria)
        self.assertEqual(len(eventos), 11)
        self.assertEqual(incertos, {'ev-001'})
        self.assertEqual(len(auditoria), 2)

    def test_pagamentos(self):
        auditoria = []
        tribunal = ler_cadastro('tribunal.csv', auditoria)
        dados = carregar_json('pagamentos.json')
        aceitos = tratar_pagamentos(dados, tribunal, auditoria)
        self.assertEqual({p['evento_id'] for p in aceitos}, {'ev-002', 'ev-003', 'ev-005', 'ev-006', 'ev-008', 'ev-011'})
        self.assertEqual(sum(p['valor'] for p in aceitos), Decimal('23700.50'))
        outros = tratar_pagamentos(list(reversed(dados)), tribunal, [])
        self.assertEqual({p['evento_id']: p for p in aceitos}, {p['evento_id']: p for p in outros})

    def test_reexecucao(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta)
            executar(destino)
            antes = {p.name: p.read_bytes() for p in destino.iterdir()}
            executar(destino)
            depois = {p.name: p.read_bytes() for p in destino.iterdir()}
            self.assertEqual(antes, depois)

    def test_atualizado_em_nulo(self):
        dados = carregar_json('pagamentos.json')
        invalido = dict(dados[2], atualizado_em=None)
        tribunal = ler_cadastro('tribunal.csv', [])
        auditoria = []
        aceitos = tratar_pagamentos([invalido, dados[-1]], tribunal, auditoria)
        self.assertEqual([p['evento_id'] for p in aceitos], ['ev-011'])
        self.assertEqual(auditoria[0]['fonte'], 'pagamentos.json')
        self.assertEqual(auditoria[0]['registro'], 1)
        self.assertEqual(auditoria[0]['status'], 'descartado')
        self.assertIn('atualizado_em', auditoria[0]['motivo'])
        self.assertEqual(auditoria[0]['original'], invalido)

    def test_atualizado_em_numerico(self):
        dados = carregar_json('pagamentos.json')
        invalido = dict(dados[2], atualizado_em=123)
        tribunal = ler_cadastro('tribunal.csv', [])
        auditoria = []
        aceitos = tratar_pagamentos([invalido, dados[-1]], tribunal, auditoria)
        self.assertEqual([p['evento_id'] for p in aceitos], ['ev-011'])
        self.assertEqual(auditoria[0]['fonte'], 'pagamentos.json')
        self.assertEqual(auditoria[0]['registro'], 1)
        self.assertEqual(auditoria[0]['status'], 'descartado')
        self.assertIn('atualizado_em', auditoria[0]['motivo'])
        self.assertEqual(auditoria[0]['original'], invalido)

    def test_elementos_invalidos_no_lote(self):
        invalidos = [None, 123, 'texto', []]
        valido = carregar_json('pagamentos.json')[5]
        tribunal = ler_cadastro('tribunal.csv', [])
        auditoria = []
        aceitos = tratar_pagamentos(invalidos + [valido], tribunal, auditoria)
        self.assertEqual([p['evento_id'] for p in aceitos], ['ev-005'])
        self.assertEqual(len(auditoria), 4)
        for linha, ocorrencia in enumerate(auditoria, 1):
            self.assertEqual(ocorrencia['fonte'], 'pagamentos.json')
            self.assertEqual(ocorrencia['registro'], linha)
            self.assertEqual(ocorrencia['status'], 'descartado')
            self.assertEqual(ocorrencia['motivo'], 'Evento deve ser um objeto JSON')
            self.assertEqual(ocorrencia['original'], invalidos[linha - 1])

    def test_conciliacao_valor_face(self):
        tribunal = ler_cadastro('tribunal.csv', [])
        hub = ler_cadastro('hub.csv', [])
        _, comparacao = conciliar(tribunal, hub, {}, [], [])
        registro = next(r for r in comparacao if r['processo'] == '00234562120208260053')
        self.assertEqual(registro['face_tribunal'], Decimal('30000.00'))
        self.assertEqual(registro['face_hub'], Decimal('31000.00'))
        self.assertIn('Valor de face divergente', registro['divergencias'])

    def test_conciliacao_ente(self):
        tribunal = ler_cadastro('tribunal.csv', [])
        hub = ler_cadastro('hub.csv', [])
        _, comparacao = conciliar(tribunal, hub, {}, [], [])
        registro = next(r for r in comparacao if r['processo'] == '00456784320215020011')
        self.assertEqual(registro['ente_tribunal'], 'União')
        self.assertEqual(registro['ente_hub'], 'Município de Santos')
        self.assertIn('Ente divergente', registro['divergencias'])

    def test_conciliacao_ausencias(self):
        tribunal = ler_cadastro('tribunal.csv', [])
        hub = ler_cadastro('hub.csv', [])
        base, comparacao = conciliar(tribunal, hub, {}, [], [])
        por_processo = {r['processo']: r for r in comparacao}
        so_hub = por_processo['00567895420174036100']
        so_tribunal = por_processo['00678906520168260053']
        self.assertIn('Ausente no tribunal', so_hub['divergencias'])
        self.assertEqual(so_hub['ente_tribunal'], '')
        self.assertIn('Ausente no hub', so_tribunal['divergencias'])
        self.assertEqual(so_tribunal['ente_hub'], '')
        self.assertEqual(len(comparacao), 6)
        self.assertEqual({r['processo'] for r in base}, set(tribunal))

    def test_preservacao_fontes(self):
        raiz = Path(__file__).resolve().parent
        fontes = list((raiz / 'dados').iterdir())
        fontes += [raiz / nome for nome in ('ENUNCIADO.md', 'DOCUMENTACAO_TRIBUNAL.md', 'schema.sql')]
        antes = {p: sha256(p.read_bytes()).hexdigest() for p in fontes}
        with tempfile.TemporaryDirectory() as pasta:
            executar(Path(pasta))
        depois = {p: sha256(p.read_bytes()).hexdigest() for p in fontes}
        self.assertEqual(antes, depois)

    def test_apresentacao_hub_invalida(self):
        cnj = '00234562120208260053'
        registros = carregar_json('apresentacoes.json')
        hub = ler_cadastro('hub.csv', [])
        hub[cnj]['apresentado_em'] = '2025-02-30'
        auditoria = []
        prazos = tratar_apresentacoes(registros, auditoria, hub)
        self.assertIsNone(prazos[cnj])
        ocorrencias = [r for r in auditoria if r['fonte'] == 'hub.csv']
        self.assertEqual(len(ocorrencias), 1)
        self.assertEqual(ocorrencias[0]['registro'], cnj)
        self.assertEqual(ocorrencias[0]['status'], 'incerto')
        self.assertIn('Apresentacao do hub invalida', ocorrencias[0]['motivo'])
        self.assertEqual(hub[cnj]['apresentado_em'], '2025-02-30')

    def test_apresentacao_hub_divergente(self):
        casos = [('00234562120208260053', '2025-04-04'),
                 ('00456784320215020011', '2025-04-03T02:30:00Z')]
        for cnj, texto in casos:
            with self.subTest(cnj=cnj):
                registros = carregar_json('apresentacoes.json')
                hub = ler_cadastro('hub.csv', [])
                hub[cnj]['apresentado_em'] = texto
                auditoria = []
                prazos = tratar_apresentacoes(registros, auditoria, hub)
                self.assertIsNone(prazos[cnj])
                ocorrencias = [r for r in auditoria if r['fonte'] == 'hub.csv']
                self.assertEqual(len(ocorrencias), 1)
                self.assertEqual(ocorrencias[0]['registro'], cnj)
                self.assertEqual(ocorrencias[0]['status'], 'incerto')
                self.assertIn('Data ou fuso', ocorrencias[0]['motivo'])
                self.assertEqual(ocorrencias[0]['original']['hub'], texto)
                self.assertEqual(hub[cnj]['apresentado_em'], texto)


if __name__ == '__main__':
    unittest.main()
