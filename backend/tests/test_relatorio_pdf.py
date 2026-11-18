# ruff: noqa: PLR2004
import json
from pathlib import Path
from types import SimpleNamespace

from load.helpers import GitHubError
from reports.documento import (
    BlocoDesvio,
    BlocoExpressao,
    BlocoReferencia,
    BlocoTabela,
    montar_regra,
)
from reports.erros import detalhe_github, erro_de_leitura, regra_citada
from reports.pdf import PedidoPdf, gerar_pdf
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
        [['request']],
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
