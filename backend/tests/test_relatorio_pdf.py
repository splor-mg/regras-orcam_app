# ruff: noqa: PLR2004
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from load.helpers import GitHubError
from reports.documento import (
    BlocoCaminho,
    BlocoDesvio,
    BlocoExpressao,
    BlocoReferencia,
    BlocoTabela,
    montar_regra,
)
from reports.erros import detalhe_github, erro_de_leitura, regra_citada
from reports.pdf import PedidoPdf, gerar_pdf, nome_arquivo, validar_ano
from reports.texto import tabelas_da_decisao, traduz_celula

_ASPS = Path(
    '/home/x14808742640/splor-repos/aid-repos/'
    'regras_teste/rules/DCAF/relatorios/is_asps_desp.json'
)
_IBS = Path(
    '/home/x14808742640/splor-repos/aid-repos/'
    'regras_teste/rules/DCAF/relatorios/is_ibs.json'
)


def _tabela(content: dict, ano: str | None):
    tabelas = tabelas_da_decisao(content)
    return next(item for item in tabelas if item.ano == ano)


def _tabelas_do(doc):
    achadas = []

    def andar(blocos):
        for bloco in blocos:
            if isinstance(bloco, BlocoTabela):
                achadas.append(bloco)
            elif isinstance(bloco, BlocoDesvio):
                for caminho in bloco.caminhos:
                    andar(caminho.blocos)
            elif isinstance(bloco, BlocoCaminho):
                andar(bloco.blocos)

    andar(doc.blocos)
    return achadas


def _decisao_por_ano(regras: list[dict]):
    return {
        'inputs': [
            {'id': 'ano', 'name': 'ano'},
            {'id': 'receita_cod', 'name': 'receita_cod'},
        ],
        'outputs': [{'id': 'resultado', 'name': 'resultado'}],
        'rules': regras,
    }


def test_celula_traduz_lista_diferenca_e_prefixo():
    assert traduz_celula('10, 71, 19') == '10, 71 ou 19'
    assert traduz_celula('!= 45 and != 46 and != 95 and != 96') == (
        'diferente de 45, 46, 95 e 96'
    )
    assert (
        traduz_celula('startsWith($, "11165001") or startsWith($, "91165001")')
        == 'começa com 11165001 ou com 91165001'
    )
    assert traduz_celula('true') == 'verdadeiro'
    assert traduz_celula('') == 'qualquer'


def test_sem_ano_fica_uma_tabela():
    content = {
        'inputs': [
            {'id': 'uo_cod', 'name': 'uo_cod'},
            {'id': 'modalidade_cod', 'name': 'modalidade_cod'},
        ],
        'outputs': [{'id': 'intra_saude', 'name': 'intra_saude'}],
        'rules': [
            {
                'uo_cod': '4291',
                'modalidade_cod': '91',
                'intra_saude': 'true',
            },
            {
                'uo_cod': '',
                'modalidade_cod': '',
                'intra_saude': 'false',
            },
        ],
    }
    tabelas = tabelas_da_decisao(content)
    assert len(tabelas) == 1
    assert tabelas[0].ano is None
    assert tabelas[0].colunas == ['uo_cod', 'modalidade_cod']
    assert tabelas[0].linhas == [['4291', '91']]


def test_ano_aberto_vira_fatia():
    content = {
        'inputs': [
            {'id': 'ano', 'name': 'ano'},
            {'id': 'receita_cod', 'name': 'receita_cod'},
        ],
        'outputs': [{'id': 'ibs_principal', 'name': 'ibs_principal'}],
        'rules': [
            {
                'ano': '>=2026',
                'receita_cod': (
                    'startsWith($, "11165001") or startsWith($, "91165001")'
                ),
                'ibs_principal': 'true',
            },
            {'ano': '', 'receita_cod': '', 'ibs_principal': 'false'},
        ],
    }
    tabela = _tabela(content, '2026 em diante')
    assert tabela.colunas == ['receita_cod']
    assert tabela.linhas == [['começa com 11165001 ou com 91165001']]


def test_is_asps_desp_separa_caminhos_e_anos():
    jdm = json.loads(_ASPS.read_text(encoding='utf-8'))
    doc = montar_regra(jdm, 'is_asps_desp')
    assert isinstance(doc.blocos[0], BlocoReferencia)
    assert doc.blocos[0].chave == 'is_intra_saude_desp'
    nomes = [
        [[caixa.nome for caixa in coluna] for coluna in etapa]
        for etapa in doc.grafo
    ]
    assert nomes == [
            [['input']],
        [['is_intra_saude_desp']],
        [['asps_desp_switch']],
        [['asps_desp_acao'], ['asps_desp_ei']],
        [['asps']],
    ]
    desvios = [bloco for bloco in doc.blocos if isinstance(bloco, BlocoDesvio)]
    assert len(desvios) == 1
    assert desvios[0].titulo == 'caminho acao e caminho EI'
    assert desvios[0].condicao == (
        'Se o campo elemento_item_cod estiver preenchido, '
        'aciona o caminho EI. '
        'Nos demais casos, aciona o caminho acao.'
    )
    caminhos = desvios[0].caminhos
    assert [caminho.titulo for caminho in caminhos] == [
        'caminho acao',
        'caminho EI',
    ]
    acao = caminhos[0].blocos[0]
    elemento = caminhos[1].blocos[0]
    assert isinstance(acao, BlocoTabela)
    assert isinstance(elemento, BlocoTabela)
    por_ano = {tabela.ano: tabela for tabela in acao.tabelas}
    assert por_ano['Até 2011'].notas == []
    assert len(por_ano['Até 2011'].linhas) == 5
    assert len(por_ano['2016'].linhas) == 3
    assert any('1691' in celula for celula in por_ano['2016'].linhas[2])
    assert len(por_ano['2026 em diante'].linhas) == 3
    assert 'Ano' not in por_ano['2012 ou 2013'].colunas
    elemento_ano = {tabela.ano: tabela for tabela in elemento.tabelas}
    assert elemento_ano['2016'].linhas[2][1] == '2311'
    assert len(elemento_ano['2021 ou 2022'].linhas) == 2
    assert 'elemento_item_cod' in elemento_ano['2020'].colunas
    assert 'elemento_item_cod' not in por_ano['2020'].colunas


def test_is_ibs_traduz_expressao_e_tabelas():
    jdm = json.loads(_IBS.read_text(encoding='utf-8'))
    doc = montar_regra(jdm, 'is_ibs')
    tabelas = [bloco for bloco in doc.blocos if isinstance(bloco, BlocoTabela)]
    expressoes = [
        bloco for bloco in doc.blocos if isinstance(bloco, BlocoExpressao)
    ]
    assert len(tabelas) == 4
    assert tabelas[0].tabelas[0].ano == '2026 em diante'
    assert expressoes[0].linhas == [('receita_cod', 'string(receita_cod)')]
    assert expressoes[0].repassa is True
    assert expressoes[1].linhas[0][1] == (
        'ibs_principal or ibs_mjm or ibs_da or ibs_mjm_da'
    )


def test_falha_do_github_explica_a_regra_e_o_motivo():
    regra = SimpleNamespace(nome='is_ibs', sha='abc123')
    erro = GitHubError(401, 'Falha ao chamar GET /blobs/abc123')
    assert regra_citada([regra], erro) == 'is_ibs'
    assert detalhe_github(erro, 'baixar a regra is_ibs') == (
        'Erro de acesso ao GitHub ao baixar a regra is_ibs: '
        'não foi possível autenticar.'
    )
    assert detalhe_github(GitHubError(504, 'rede'), 'baixar as regras') == (
        'Erro de acesso ao GitHub ao baixar as regras: a conexão falhou.'
    )
    assert (
        erro_de_leitura(
            [regra],
            'A regra {nome} não pôde ser lida.',
            'Uma das regras não pôde ser lida.',
        )
        == 'A regra is_ibs não pôde ser lida.'
    )


def test_sem_coluna_ano_ignora_o_filtro():
    content = {
        'inputs': [
            {'id': 'uo_cod', 'name': 'uo_cod'},
            {'id': 'modalidade_cod', 'name': 'modalidade_cod'},
        ],
        'outputs': [{'id': 'intra_saude', 'name': 'intra_saude'}],
        'rules': [
            {
                'uo_cod': '4291',
                'modalidade_cod': '91',
                'intra_saude': 'true',
            }
        ],
    }
    assert tabelas_da_decisao(content, 2016) == tabelas_da_decisao(content)


def test_ano_escolhido_deixa_so_o_container():
    content = _decisao_por_ano([
        {'ano': '<=2011', 'receita_cod': '11', 'resultado': 'true'},
        {
            'ano': '2012, 2013',
            'receita_cod': '12',
            'resultado': 'true',
        },
        {'ano': '>=2016', 'receita_cod': '16', 'resultado': 'true'},
        {'ano': '', 'receita_cod': '', 'resultado': 'false'},
    ])
    ate_2011 = tabelas_da_decisao(content, 2008)
    assert [tabela.ano for tabela in ate_2011] == ['Até 2011']
    assert ate_2011[0].linhas == [['11']]
    meio = tabelas_da_decisao(content, 2012)
    assert [tabela.ano for tabela in meio] == ['2012 ou 2013']
    assert meio[0].linhas == [['12']]
    diante = tabelas_da_decisao(content, 2026)
    assert [tabela.ano for tabela in diante] == ['2016 em diante']
    assert diante[0].linhas == [['16']]


def test_ano_sem_regra_fica_so_com_o_aviso():
    content = _decisao_por_ano([
        {'ano': '<=2011', 'receita_cod': '11', 'resultado': 'true'},
        {'ano': '>=2016', 'receita_cod': '16', 'resultado': 'true'},
    ])
    vazio = tabelas_da_decisao(content, 2014)
    assert len(vazio) == 1
    assert vazio[0].ano == '2014'
    assert vazio[0].linhas == []


def test_ano_em_branco_vale_para_o_ano_escolhido():
    content = _decisao_por_ano([
        {'ano': '', 'receita_cod': '1', 'resultado': 'true'},
        {'ano': '', 'receita_cod': '', 'resultado': 'false'},
    ])
    tabela = tabelas_da_decisao(content, 2016)[0]
    assert tabela.ano is None
    assert tabela.linhas == [['1']]


def test_ano_ilegivel_sai_quando_um_ano_esta_escolhido():
    content = _decisao_por_ano([
        {'ano': '2016', 'receita_cod': '1', 'resultado': 'true'},
        {'ano': 'legado', 'receita_cod': '2', 'resultado': 'true'},
    ])
    escolhido = tabelas_da_decisao(content, 2016)
    assert [tabela.ano for tabela in escolhido] == ['2016']
    assert escolhido[0].linhas == [['1']]
    so_legado = _decisao_por_ano([
        {'ano': 'legado', 'receita_cod': '2', 'resultado': 'true'}
    ])
    vazio = tabelas_da_decisao(so_legado, 2016)
    assert vazio[0].ano == '2016'
    assert vazio[0].linhas == []


def test_is_asps_desp_filtra_o_container_do_ano():
    jdm = json.loads(_ASPS.read_text(encoding='utf-8'))
    cheio = montar_regra(jdm, 'is_asps_desp')
    filtrado = montar_regra(jdm, 'is_asps_desp', 2016)
    origem = {
        bloco.nome: next(
            tabela for tabela in bloco.tabelas if tabela.ano == '2016'
        )
        for bloco in _tabelas_do(cheio)
    }
    escolhidas = _tabelas_do(filtrado)
    assert escolhidas
    for bloco in escolhidas:
        assert len(bloco.tabelas) == 1
        assert bloco.tabelas[0] == origem[bloco.nome]
    antigo = montar_regra(jdm, 'is_asps_desp', 2004)
    assert {bloco.tabelas[0].ano for bloco in _tabelas_do(antigo)} == {
        'Até 2011'
    }


def test_ano_do_relatorio_respeita_o_intervalo():
    assert validar_ano(None, 2026) is None
    assert validar_ano(2002, 2026) == 2002
    assert validar_ano(2026, 2026) == 2026
    with pytest.raises(ValueError, match='2002 e 2026'):
        validar_ano(2001, 2026)
    with pytest.raises(ValueError, match='2002 e 2026'):
        validar_ano(2027, 2026)


def test_nome_do_pdf_inclui_o_ano():
    assert nome_arquivo('relatorios', 'v0.1.0', None, 2016) == (
        'relatorios-v0.1.0-2016.pdf'
    )
    assert nome_arquivo('relatorios', 'v0.1.0', 'is_ibs', 2016) == (
        'relatorios-v0.1.0-is_ibs-2016.pdf'
    )


def test_pdf_de_um_ano_continua_valido():
    jdm = json.loads(_IBS.read_text(encoding='utf-8'))
    com_regra = gerar_pdf(
        PedidoPdf(
            'DCAF',
            'relatorios',
            'v0.1.0',
            '',
            [('is_ibs', jdm)],
            False,
            2026,
        )
    )
    sem_regra = gerar_pdf(
        PedidoPdf(
            'DCAF',
            'relatorios',
            'v0.1.0',
            '',
            [('is_ibs', jdm)],
            False,
            2010,
        )
    )
    assert com_regra.startswith(b'%PDF')
    assert sem_regra.startswith(b'%PDF')


def test_pdf_de_uma_regra_e_de_um_pacote():
    jdm = json.loads(_IBS.read_text(encoding='utf-8'))
    uma = gerar_pdf(
        PedidoPdf('DCAF', 'relatorios', 'v0.1.0', '', [('is_ibs', jdm)], False)
    )
    pacote = gerar_pdf(
        PedidoPdf(
            'DCAF',
            'relatorios',
            'v0.1.0',
            'Pacote de relatórios',
            [('is_ibs', jdm), ('is_ibs', jdm)],
            True,
        )
    )
    assert uma.startswith(b'%PDF')
    assert pacote.startswith(b'%PDF')
    assert len(pacote) > len(uma)
