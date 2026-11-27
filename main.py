import csv
import json
import re
import unicodedata
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / 'dados'


def carregar_json(nome):
    with (DADOS / nome).open(encoding='utf-8') as arquivo:
        return json.load(arquivo, parse_float=Decimal)


def normalizar_valor(valor):
    texto = str(valor).strip()
    if ',' in texto:
        if not re.fullmatch(r'[0-9]+(?:,[0-9]{1,2})|[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{1,2}', texto):
            raise ValueError('Formato monetario invalido')
        texto = texto.replace('.', '').replace(',', '.')
    if not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', texto):
        raise ValueError('Valor ausente ou invalido')
    numero = Decimal(texto)
    if numero <= 0 or numero > Decimal('9999999999999.99'):
        raise ValueError('Valor fora do intervalo positivo permitido')
    if numero != numero.quantize(Decimal('0.01')):
        raise ValueError('Precisao superior a centavos')
    return numero.quantize(Decimal('0.01'))


def normalizar_cnj(processo):
    if not isinstance(processo, str):
        raise ValueError('Processo invalido')
    processo = processo.strip()
    if not re.fullmatch(r'[0-9]{20}|[0-9]{7}-[0-9]{2}\.[0-9]{4}\.[0-9]\.[0-9]{2}\.[0-9]{4}', processo):
        raise ValueError('Formato CNJ invalido')
    return processo.replace('-', '').replace('.', '')


def normalizar_data(texto):
    if '/' in texto:
        return datetime.strptime(texto, '%d/%m/%Y').date()
    return date.fromisoformat(texto)


def calcular_prazo(apresentacao):
    limite = date(apresentacao.year, 4, 2)
    if apresentacao <= limite:
        ano = apresentacao.year + 1
    else:
        ano = apresentacao.year + 2
    return date(ano, 12, 31)


def prazo_apresentacao(texto):
    if not isinstance(texto, str):
        raise ValueError('Apresentacao deve ser texto com data ou data e fuso')
    if len(texto) == 10:
        return calcular_prazo(date.fromisoformat(texto)), False
    instante = datetime.fromisoformat(texto.replace('Z', '+00:00'))
    if instante.utcoffset() is None:
        raise ValueError('Fuso ausente')
    local = instante.astimezone(timezone(timedelta(hours=-3))).date()
    prazo = calcular_prazo(local)
    incerto = prazo != calcular_prazo(instante.date()) or prazo != calcular_prazo(instante.astimezone(timezone.utc).date())
    return prazo, incerto


def registrar(auditoria, fonte, registro, status, motivo, original, corrigido=None):
    auditoria.append(dict(fonte=fonte, registro=registro, status=status,
                          motivo=motivo, original=original, corrigido=corrigido))


def identificar_duplicatas(pagamentos, auditoria):
    eventos = {}
    incertos = set()
    for linha, pagamento in enumerate(pagamentos, 1):
        if not isinstance(pagamento, dict):
            registrar(auditoria, 'pagamentos.json', linha, 'descartado', 'Evento deve ser um objeto JSON', pagamento)
            continue
        evento_id = pagamento.get('evento_id')
        if not isinstance(evento_id, str) or not evento_id.strip():
            registrar(auditoria, 'pagamentos.json', linha, 'descartado', 'ID ausente', pagamento)
            continue
        if evento_id not in eventos:
            eventos[evento_id] = (linha, pagamento)
        else:
            linha_anterior, anterior = eventos[evento_id]
            if pagamento == anterior:
                registrar(auditoria, 'pagamentos.json', linha, 'descartado', 'Duplicata identica', pagamento, {'registro_mantido': linha_anterior})
            else:
                incertos.add(evento_id)
                registrar(auditoria, 'pagamentos.json', linha, 'incerto', 'Versoes divergentes; nenhuma contabilizada', {'registro_anterior': linha_anterior, 'anterior': anterior, 'recebido': pagamento})
    return eventos, incertos


def ler_cadastro(nome, auditoria):
    tribunal = nome == 'tribunal.csv'
    encoding = 'cp1252' if tribunal else 'utf-8-sig'
    separador = ';' if tribunal else ','
    if tribunal:
        registrar(auditoria, nome, 'arquivo', 'corrigido', 'Leitura CP1252 e ponto e virgula; divergencia do leiaute', 'UTF-8 e virgula', 'CP1252 e ponto e virgula')
    cadastro = {}
    conflitos = set()
    with (DADOS / nome).open(encoding=encoding, newline='') as arquivo:
        for linha, registro in enumerate(csv.DictReader(arquivo, delimiter=separador), 2):
            try:
                cnj = normalizar_cnj(registro['numero_processo' if tribunal else 'processo'])
                valor = normalizar_valor(registro['valor_face'])
                ente = registro['ente_devedor' if tribunal else 'ente'].strip()
                if not ente:
                    raise ValueError('Ente ausente')
                limpo = dict(registro, cnj=cnj, valor_face=valor, ente=ente)
                if cnj in cadastro:
                    conflitos.add(cnj)
                    registrar(auditoria, nome, linha, 'incerto', 'CNJ repetido no cadastro', registro, cadastro[cnj])
                else:
                    cadastro[cnj] = limpo
                if cnj != registro['numero_processo' if tribunal else 'processo'] or str(valor) != registro['valor_face']:
                    registrar(auditoria, nome, linha, 'corrigido', 'Normalizacao de cadastro', registro, limpo)
            except (ValueError, KeyError, TypeError, InvalidOperation) as erro:
                registrar(auditoria, nome, linha, 'descartado', str(erro), registro)
    for cnj in conflitos:
        del cadastro[cnj]
    return cadastro


def tratar_pagamentos(pagamentos, processos, auditoria):
    eventos, incertos = identificar_duplicatas(pagamentos, auditoria)
    validos = []
    for evento_id, (linha, pagamento) in eventos.items():
        if evento_id in incertos:
            continue
        try:
            cnj = normalizar_cnj(pagamento['processo'])
            valor = normalizar_valor(pagamento['valor'])
            pago_em = normalizar_data(pagamento['data_pagamento'])
            if not isinstance(pagamento['atualizado_em'], str):
                raise ValueError('atualizado_em deve ser texto com data, hora e fuso')
            atualizado = datetime.fromisoformat(pagamento['atualizado_em'].replace('Z', '+00:00'))
            if atualizado.utcoffset() is None:
                raise ValueError('Atualizacao sem fuso')
            if pagamento['tipo'] != 'pagamento':
                registrar(auditoria, 'pagamentos.json', linha, 'incerto', 'Tipo sem regra confirmada', pagamento)
                continue
            if cnj not in processos:
                registrar(auditoria, 'pagamentos.json', linha, 'incerto', 'Processo ausente no tribunal', pagamento)
                continue
            limpo = dict(pagamento, processo=cnj, valor=valor, data_pagamento=str(pago_em))
            validos.append(limpo)
            if limpo != pagamento or isinstance(pagamento['valor'], str):
                registrar(auditoria, 'pagamentos.json', linha, 'corrigido', 'Normalizacao de processo, valor ou data', pagamento, limpo)
        except (ValueError, KeyError, TypeError, InvalidOperation) as erro:
            registrar(auditoria, 'pagamentos.json', linha, 'descartado', str(erro), pagamento)
    return validos


def tratar_apresentacoes(registros, auditoria, hub=None):
    prazos = {}
    apresentacoes = {}
    conflitos = set()
    for linha, registro in enumerate(registros, 1):
        try:
            cnj = normalizar_cnj(registro['processo'])
            prazo, incerto = prazo_apresentacao(registro['apresentado_em'])
            apresentacoes[cnj] = registro['apresentado_em']
            if cnj in prazos:
                conflitos.add(cnj)
                registrar(auditoria, 'apresentacoes.json', linha, 'incerto', 'Apresentacao repetida', registro)
            prazos[cnj] = None if incerto else str(prazo)
            registrar(auditoria, 'apresentacoes.json', linha, 'incerto' if incerto else 'corrigido', 'Prazo depende do fuso de negocio' if incerto else 'Prazo calculado pela regra do case', registro, {'prazo_hipotese_UTC_menos_3': str(prazo)})
        except (ValueError, KeyError, TypeError) as erro:
            registrar(auditoria, 'apresentacoes.json', linha, 'descartado', str(erro), registro)
    for cnj in conflitos:
        prazos[cnj] = None
    if hub is not None:
        for cnj, cadastro in hub.items():
            try:
                prazo_apresentacao(cadastro['apresentado_em'])
            except (ValueError, KeyError, TypeError) as erro:
                registrar(auditoria, 'hub.csv', cnj, 'incerto', 'Apresentacao do hub invalida: ' + str(erro), cadastro)
                prazos[cnj] = None
                continue
            if cnj in apresentacoes and cadastro['apresentado_em'] != apresentacoes[cnj]:
                registrar(auditoria, 'hub.csv', cnj, 'incerto', 'Data ou fuso da apresentacao diverge entre hub e apresentacoes.json',
                          {'hub': cadastro['apresentado_em'], 'apresentacoes.json': apresentacoes[cnj]})
                prazos[cnj] = None
    return prazos


def normalizar_ente(ente):
    texto = unicodedata.normalize('NFD', ente.casefold())
    return ' '.join(''.join(c for c in texto if not unicodedata.combining(c)).split())


def conciliar(tribunal, hub, prazos, pagamentos, auditoria):
    base = []
    comparacao = []
    for cnj in sorted(set(tribunal) | set(hub)):
        t = tribunal.get(cnj)
        h = hub.get(cnj)
        motivos = []
        if t is None or h is None:
            motivos.append('Ausente no tribunal' if t is None else 'Ausente no hub')
        else:
            if normalizar_ente(t['ente']) != normalizar_ente(h['ente']):
                motivos.append('Ente divergente')
            if t['valor_face'] != h['valor_face']:
                motivos.append('Valor de face divergente')
            if t['ente'] != h['ente'] and normalizar_ente(t['ente']) == normalizar_ente(h['ente']):
                registrar(auditoria, 'conciliacao', cnj, 'corrigido', 'Diferenca textual do ente', h['ente'], t['ente'])
        prazo = prazos.get(cnj)
        if prazo is None:
            motivos.append('Prazo incerto ou ausente')
        elif h and prazo != h['prazo_pagamento']:
            motivos.append('Prazo do hub divergente')
            registrar(auditoria, 'conciliacao', cnj, 'corrigido', 'Prazo recalculado', h['prazo_pagamento'], prazo)
        if motivos:
            registrar(auditoria, 'conciliacao', cnj, 'incerto', '; '.join(motivos), {'tribunal': t, 'hub': h}, {'prazo_calculado': prazo})
        comparacao.append(dict(processo=cnj, ente_tribunal=t['ente'] if t else '', ente_hub=h['ente'] if h else '', face_tribunal=t['valor_face'] if t else '', face_hub=h['valor_face'] if h else '', prazo_calculado=prazo or '', prazo_hub=h['prazo_pagamento'] if h else '', divergencias='; '.join(motivos)))
        if t:
            subtotal = Decimal('0.00')
            for pagamento in pagamentos:
                if pagamento['processo'] == cnj:
                    subtotal += pagamento['valor']
            base.append(dict(processo=cnj, ente_tribunal=t['ente'], valor_face_tribunal=t['valor_face'], prazo_calculado=prazo or '', subtotal_eventos_aceitos=subtotal, status='PARCIAL - nao representa saldo historico; revisar auditoria'))
    return base, comparacao


def salvar_csv(caminho, registros, campos):
    with caminho.open('w', encoding='utf-8', newline='') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(registros)


def executar(destino):
    auditoria = []
    tribunal = ler_cadastro('tribunal.csv', auditoria)
    hub = ler_cadastro('hub.csv', auditoria)
    pagamentos = tratar_pagamentos(carregar_json('pagamentos.json'), tribunal, auditoria)
    prazos = tratar_apresentacoes(carregar_json('apresentacoes.json'), auditoria, hub)
    base, comparacao = conciliar(tribunal, hub, prazos, pagamentos, auditoria)
    destino.mkdir(parents=True, exist_ok=True)
    salvar_csv(destino / 'pagamentos_tratados.csv', pagamentos, ['evento_id', 'processo', 'valor', 'data_pagamento', 'tipo', 'atualizado_em'])
    salvar_csv(destino / 'base_tratada.csv', base, ['processo', 'ente_tribunal', 'valor_face_tribunal', 'prazo_calculado', 'subtotal_eventos_aceitos', 'status'])
    salvar_csv(destino / 'conciliacao.csv', comparacao, ['processo', 'ente_tribunal', 'ente_hub', 'face_tribunal', 'face_hub', 'prazo_calculado', 'prazo_hub', 'divergencias'])
    with (destino / 'auditoria.json').open('w', encoding='utf-8') as arquivo:
        json.dump(auditoria, arquivo, ensure_ascii=False, indent=2, default=str)
    print('Eventos aceitos:', len(pagamentos))
    print('Processos no tribunal:', len(base))
    print('Ocorrencias auditadas:', len(auditoria))


if __name__ == '__main__':
    executar(PASTA / 'resultados')
