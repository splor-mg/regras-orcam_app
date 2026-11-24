import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

from reports.documento import (
    Bloco,
    BlocoCaminho,
    BlocoDesvio,
    BlocoExpressao,
    BlocoReferencia,
    BlocoTabela,
    BlocoTexto,
    CaixaGrafo,
    RegraDoc,
    montar_regra,
)
from reports.texto import Tabela

_MARGEM = 16
_COLUNAS_MIUDAS = 6
_FOLGA_CAMINHO = 34
_FOLGA_TABELA = 30
_FOLGA_ANO = 26
_RECUO_CAMINHO = 6
_ALTURA_CAIXA = 9
_SETA = 7
_FONTE_MINIMA = 6.5
_TEXTO = (32, 32, 32)
_SECUNDARIO = (108, 108, 108)
_LINHA = (214, 214, 214)
_LINHA_FORTE = (55, 55, 55)
_CABECALHO = (232, 232, 232)
_QUALQUER = (132, 132, 132)
_SETA_COR = (90, 90, 90)
_FONTE = 'TimesNewRoman'
ANO_INICIAL = 2002
_FONTES = (
    (
        Path('/mnt/c/Windows/Fonts/times.ttf'),
        Path('/mnt/c/Windows/Fonts/timesbd.ttf'),
        Path('/mnt/c/Windows/Fonts/timesi.ttf'),
        Path('/mnt/c/Windows/Fonts/timesbi.ttf'),
    ),
    (
        Path('/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf'),
        Path(
            '/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Bold.ttf'
        ),
        Path(
            '/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Italic.ttf'
        ),
        Path(
            '/usr/share/fonts/truetype/msttcorefonts/'
            'Times_New_Roman_Bold_Italic.ttf'
        ),
    ),
    (
        Path('C:/Windows/Fonts/times.ttf'),
        Path('C:/Windows/Fonts/timesbd.ttf'),
        Path('C:/Windows/Fonts/timesi.ttf'),
        Path('C:/Windows/Fonts/timesbi.ttf'),
    ),
    (
        Path(
            '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf'
        ),
        Path('/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'),
        Path(
            '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf'
        ),
        Path(
            '/usr/share/fonts/truetype/liberation/'
            'LiberationSerif-BoldItalic.ttf'
        ),
    ),
)


@dataclass
class _Trilho:
    cor: tuple[int, int, int]
    x: float
    y: float
    margem: float


@dataclass
class _Ponto:
    x: float
    topo: float
    base: float
    pagina: int


@dataclass
class PedidoPdf:
    equipe: str
    pacote: str
    versao: str
    descricao: str
    regras: list[tuple[str, dict]]
    capa: bool
    ano: int | None = None


def validar_ano(ano: int | None, atual: int | None = None) -> int | None:
    if ano is None:
        return None
    limite = date.today().year if atual is None else atual
    if ano < ANO_INICIAL or ano > limite:
        raise ValueError(f'O ano deve estar entre {ANO_INICIAL} e {limite}.')
    return ano


def _com_maiuscula(texto: str) -> str:
    if not texto:
        return texto
    return texto[:1].upper() + texto[1:]


def _contexto(*partes: str | int | None) -> str:
    return '  ·  '.join(str(parte) for parte in partes if parte is not None)


def _texto(pdf: FPDF, altura: float, texto: str, **extras) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        0,
        altura,
        texto,
        new_x='LMARGIN',
        new_y='NEXT',
        **extras,
    )


def nome_arquivo(
    pacote: str, versao: str, regra: str | None, ano: int | None = None
) -> str:
    partes = [pacote, versao]
    if regra:
        partes.append(regra.replace('/', '-'))
    if ano is not None:
        partes.append(str(ano))
    bruto = '-'.join(partes)
    seguro = re.sub(r'[^A-Za-z0-9._-]+', '-', bruto).strip('-')
    return f'{seguro or "relatorio"}.pdf'


def gerar_pdf(pedido: PedidoPdf) -> bytes:
    docs = [montar_regra(jdm, nome, pedido.ano) for nome, jdm in pedido.regras]
    pdf = _RelatorioPDF(pedido.pacote, pedido.versao, pedido.ano)
    pdf.fonte = _registrar_fonte(pdf)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(_MARGEM, 18, _MARGEM)
    if pedido.capa:
        pdf.add_page()
        _capa(pdf, pedido, docs)
    for doc in docs:
        pdf.trilhos.clear()
        pdf.add_page()
        _regra(pdf, pedido, doc)
    return bytes(pdf.output())


def _registrar_fonte(pdf: FPDF) -> str:
    for regular, negrito, italico, negrito_italico in _FONTES:
        if not regular.is_file() or not negrito.is_file():
            continue
        pdf.add_font(_FONTE, '', str(regular))
        pdf.add_font(_FONTE, 'B', str(negrito))
        if italico.is_file():
            pdf.add_font(_FONTE, 'I', str(italico))
        if negrito_italico.is_file():
            pdf.add_font(_FONTE, 'BI', str(negrito_italico))
        return _FONTE
    return 'Times'


class _RelatorioPDF(FPDF):
    def __init__(self, pacote: str, versao: str, ano: int | None = None):
        super().__init__()
        self.pacote = pacote
        self.versao = versao
        self.ano = ano
        self.fonte = 'Times'
        self.trilhos: list[_Trilho] = []

    def header(self):
        if not self.trilhos:
            return
        y = self.get_y()
        for trilho in self.trilhos:
            trilho.y = y

    def footer(self):
        fim = self.h - 16
        for trilho in self.trilhos:
            _linha_trilho(self, trilho.cor, trilho.x, trilho.y, fim)
        self.set_y(-14)
        self.set_draw_color(*_LINHA)
        self.set_line_width(0.2)
        y = self.get_y()
        self.line(self.l_margin, y, self.l_margin + self.epw, y)
        self.ln(1.5)
        self.set_font(self.fonte, '', 8)
        self.set_text_color(*_SECUNDARIO)
        self.cell(
            0,
            6,
            _contexto(self.pacote, self.versao, self.ano, self.page_no()),
            align='C',
        )


def _fio(
    pdf: _RelatorioPDF,
    cor: tuple[int, int, int],
    espessura: float,
) -> None:
    y = pdf.get_y()
    pdf.set_draw_color(*cor)
    pdf.set_line_width(espessura)
    pdf.line(pdf.l_margin, y, pdf.l_margin + pdf.epw, y)
    pdf.set_line_width(0.2)


def _capa(
    pdf: _RelatorioPDF, pedido: PedidoPdf, regras: list[RegraDoc]
) -> None:
    pdf.set_text_color(*_TEXTO)
    pdf.set_font(pdf.fonte, 'B', 22)
    _texto(pdf, 11, _com_maiuscula(pedido.pacote))
    pdf.ln(1)
    _fio(pdf, _LINHA_FORTE, 0.5)
    pdf.ln(4)
    pdf.set_font(pdf.fonte, '', 11)
    pdf.set_text_color(*_SECUNDARIO)
    pdf.cell(
        0,
        6,
        _contexto(pedido.equipe, pedido.versao, pedido.ano),
        new_x='LMARGIN',
        new_y='NEXT',
    )
    pdf.ln(4)
    pdf.set_text_color(*_TEXTO)
    if pedido.descricao.strip():
        pdf.set_font(pdf.fonte, '', 11)
        _texto(pdf, 6, pedido.descricao.strip())
        pdf.ln(4)
    pdf.set_font(pdf.fonte, 'B', 13)
    pdf.cell(0, 7, 'Regras', new_x='LMARGIN', new_y='NEXT')
    pdf.ln(0.5)
    _fio(pdf, _LINHA, 0.25)
    pdf.ln(3)
    pdf.set_font(pdf.fonte, '', 11)
    if not regras:
        pdf.set_text_color(*_SECUNDARIO)
        _texto(pdf, 6, 'Este pacote não tem regras ativas nesta versão.')
        return
    for regra in regras:
        pdf.cell(
            0,
            6.5,
            _com_maiuscula(regra.nome),
            new_x='LMARGIN',
            new_y='NEXT',
        )


def _regra(pdf: _RelatorioPDF, pedido: PedidoPdf, doc: RegraDoc) -> None:
    pdf.set_text_color(*_TEXTO)
    pdf.set_font(pdf.fonte, 'B', 24)
    _texto(pdf, 12, _com_maiuscula(doc.nome))
    pdf.set_font(pdf.fonte, '', 10)
    pdf.set_text_color(*_SECUNDARIO)
    pdf.cell(
        0,
        5,
        _contexto(pedido.equipe, pedido.pacote, pedido.versao, pedido.ano),
        new_x='LMARGIN',
        new_y='NEXT',
    )
    pdf.ln(1.5)
    _fio(pdf, _LINHA_FORTE, 0.7)
    pdf.ln(5)
    pdf.set_text_color(*_TEXTO)
    _grafo(pdf, doc.grafo)
    for bloco in doc.blocos:
        _bloco(pdf, bloco)
    pdf.trilhos.clear()


def _bloco(pdf: _RelatorioPDF, bloco: Bloco) -> None:
    if isinstance(bloco, BlocoDesvio):
        _desvio(pdf, bloco)
    elif isinstance(bloco, BlocoCaminho):
        _caminho(pdf, bloco)
    elif isinstance(bloco, BlocoTabela):
        _tabelas(pdf, bloco)
    elif isinstance(bloco, BlocoReferencia):
        _referencia(pdf, bloco)
    elif isinstance(bloco, BlocoExpressao):
        _expressao(pdf, bloco)
    elif isinstance(bloco, BlocoTexto):
        pdf.set_text_color(*_TEXTO)
        pdf.set_font(pdf.fonte, '', 10)
        _texto(pdf, 5, bloco.texto)
        _espaco(pdf, 3)


def _cabe(pdf: _RelatorioPDF, altura: float) -> None:
    if pdf.get_y() + altura > pdf.page_break_trigger:
        pdf.add_page()


def _espaco(pdf: _RelatorioPDF, altura: float) -> None:
    if pdf.get_y() + altura <= pdf.page_break_trigger:
        pdf.ln(altura)


def _caminho(pdf: _RelatorioPDF, bloco: BlocoCaminho) -> None:
    _cabe(pdf, _FOLGA_CAMINHO)
    margem = pdf.l_margin
    y = pdf.get_y()
    pdf.set_left_margin(margem + _RECUO_CAMINHO)
    pdf.set_x(pdf.l_margin)
    pdf.set_font(pdf.fonte, 'B', 14)
    pdf.set_text_color(*bloco.cor)
    _texto(pdf, 7, _com_maiuscula(bloco.titulo))
    pdf.set_text_color(*_TEXTO)
    pdf.ln(1)
    pdf.trilhos.append(_Trilho(bloco.cor, margem + 0.3, y, margem))
    for filho in bloco.blocos:
        _bloco(pdf, filho)
    trilho = pdf.trilhos.pop()
    fim = min(pdf.get_y() + 1, pdf.page_break_trigger)
    _linha_trilho(pdf, trilho.cor, trilho.x, trilho.y, fim)
    pdf.set_left_margin(trilho.margem)
    pdf.set_x(trilho.margem)
    _espaco(pdf, 3)


def _linha_trilho(
    pdf: _RelatorioPDF,
    cor: tuple[int, int, int],
    x: float,
    y0: float,
    y1: float,
) -> None:
    if y1 <= y0:
        return
    pdf.set_draw_color(*cor)
    pdf.set_line_width(1.6)
    pdf.line(x, y0, x, y1)
    pdf.set_line_width(0.2)


def _tabelas(pdf: _RelatorioPDF, bloco: BlocoTabela) -> None:
    _cabe(pdf, _FOLGA_TABELA)
    pdf.ln(2)
    pdf.set_text_color(*_TEXTO)
    pdf.set_font(pdf.fonte, 'B', 13)
    _texto(pdf, 7, _com_maiuscula(bloco.nome))
    pdf.ln(0.4)
    _fio(pdf, _LINHA_FORTE, 0.35)
    pdf.ln(3)
    for indice, tabela in enumerate(bloco.tabelas):
        if indice:
            _cabe(pdf, _FOLGA_ANO)
            pdf.ln(2)
        pdf.set_x(pdf.l_margin)
        if tabela.ano:
            pdf.set_font(pdf.fonte, '', 10)
            pdf.set_text_color(*_SECUNDARIO)
            _texto(pdf, 5, _com_maiuscula(tabela.ano))
            pdf.ln(1)
            pdf.set_text_color(*_TEXTO)
        if not tabela.linhas:
            pdf.set_font(pdf.fonte, 'I', 10)
            pdf.set_text_color(*_SECUNDARIO)
            if tabela.ano:
                aviso = 'Não há regra vigente para esse ano.'
            else:
                aviso = 'Nenhuma linha torna o resultado verdadeiro.'
            _texto(pdf, 5, aviso)
            pdf.set_text_color(*_TEXTO)
        else:
            _grade(pdf, tabela)
        _espaco(pdf, 2)


def _grade(pdf: _RelatorioPDF, tabela: Tabela) -> None:
    tamanho = 8 if len(tabela.colunas) <= _COLUNAS_MIUDAS else 7
    pdf.set_font(pdf.fonte, '', tamanho)
    pdf.set_text_color(*_TEXTO)
    pdf.set_draw_color(*_LINHA)
    pdf.set_fill_color(255, 255, 255)
    larguras = _larguras(pdf, tabela, tamanho)
    cabecalho = FontFace(
        emphasis='B',
        color=_TEXTO,
        fill_color=_CABECALHO,
        size_pt=tamanho,
    )
    apagado = FontFace(
        emphasis='I',
        color=_QUALQUER,
        fill_color=(255, 255, 255),
    )
    branco = FontFace(fill_color=(255, 255, 255), color=_TEXTO)
    with pdf.table(
        width=pdf.epw,
        col_widths=larguras,
        text_align='LEFT',
        v_align='TOP',
        headings_style=cabecalho,
        cell_fill_color=(255, 255, 255),
        cell_fill_mode='ALL',
        line_height=4.4,
        padding=1.5,
        repeat_headings=1,
    ) as grade:
        linha_cabecalho = grade.row()
        for coluna in tabela.colunas:
            linha_cabecalho.cell(coluna)
        for linha in tabela.linhas:
            row = grade.row()
            for valor in linha:
                estilo = apagado if valor == 'qualquer' else branco
                row.cell(valor, style=estilo)
    pdf.set_x(pdf.l_margin)


def _larguras(
    pdf: _RelatorioPDF, tabela: Tabela, tamanho: float
) -> tuple[float, ...]:
    total = pdf.epw
    pdf.set_font(pdf.fonte, 'B', tamanho)
    minimos = [pdf.get_string_width(coluna) + 4 for coluna in tabela.colunas]
    pdf.set_font(pdf.fonte, '', tamanho)
    folgas = []
    for indice, minimo in enumerate(minimos):
        maior = minimo
        for linha in tabela.linhas:
            maior = max(maior, pdf.get_string_width(linha[indice]) + 4)
        folgas.append(max(0.0, min(maior, total * 0.55) - minimo))
    soma_minimos = sum(minimos) or 1
    if soma_minimos >= total:
        return tuple(total * item / soma_minimos for item in minimos)
    restante = total - soma_minimos
    soma_folgas = sum(folgas)
    if not soma_folgas or soma_folgas <= restante:
        return tuple(minimo + folga for minimo, folga in zip(minimos, folgas))
    return tuple(
        minimo + restante * folga / soma_folgas
        for minimo, folga in zip(minimos, folgas)
    )


def _titulo_no(pdf: _RelatorioPDF, nome: str) -> None:
    _cabe(pdf, 16)
    pdf.ln(1)
    pdf.set_text_color(*_TEXTO)
    pdf.set_font(pdf.fonte, 'B', 13)
    _texto(pdf, 7, _com_maiuscula(nome))
    pdf.ln(0.4)
    _fio(pdf, _LINHA_FORTE, 0.35)
    pdf.ln(2)


def _desvio(pdf: _RelatorioPDF, bloco: BlocoDesvio) -> None:
    _titulo_no(pdf, bloco.titulo)
    pdf.set_font(pdf.fonte, '', 10)
    pdf.set_text_color(*_TEXTO)
    _texto(pdf, 5, bloco.condicao)
    _espaco(pdf, 2)
    for caminho in bloco.caminhos:
        _caminho(pdf, caminho)


def _referencia(pdf: _RelatorioPDF, bloco: BlocoReferencia) -> None:
    _titulo_no(pdf, bloco.nome)
    pdf.set_font(pdf.fonte, '', 10)
    pdf.set_text_color(*_TEXTO)
    _texto(pdf, 5, f'Executa a regra {bloco.chave}.')
    _espaco(pdf, 2)


def _expressao(pdf: _RelatorioPDF, bloco: BlocoExpressao) -> None:
    _titulo_no(pdf, bloco.nome)
    pdf.set_font(pdf.fonte, '', 10)
    pdf.set_text_color(*_TEXTO)
    for campo, formula in bloco.linhas:
        _texto(pdf, 5, f'{campo} = {formula}')
    _espaco(pdf, 2)


def _grafo(pdf: _RelatorioPDF, etapas: list[list[list[CaixaGrafo]]]) -> None:
    anterior: list[_Ponto] | None = None
    for etapa in etapas:
        _cabe(pdf, _ALTURA_CAIXA + _SETA)
        if anterior and anterior[0].pagina == pdf.page:
            pdf.ln(_SETA)
        else:
            anterior = None
        centros = _etapa(pdf, etapa)
        if anterior:
            _ligar(pdf, anterior, centros)
        anterior = centros
    _espaco(pdf, 4)


def _etapa(
    pdf: _RelatorioPDF, colunas: list[list[CaixaGrafo]]
) -> list[_Ponto]:
    pdf.set_font(pdf.fonte, 'B', 9)
    larguras = []
    for coluna in colunas:
        maior = 36.0
        for caixa in coluna:
            nome = _com_maiuscula(caixa.nome)
            maior = max(maior, pdf.get_string_width(nome) + 8)
        larguras.append(maior)
    folga = 5
    soma = sum(larguras) + folga * (len(colunas) - 1)
    if len(colunas) == 1:
        larguras = [min(larguras[0], pdf.epw)]
        soma = larguras[0]
    elif soma > pdf.epw:
        escala = (pdf.epw - folga * (len(colunas) - 1)) / sum(larguras)
        larguras = [item * escala for item in larguras]
        soma = pdf.epw
    x = pdf.l_margin + (pdf.epw - soma) / 2
    y0 = pdf.get_y()
    pontos = []
    altura = 0.0
    for coluna, largura in zip(colunas, larguras):
        y = y0
        for indice, caixa in enumerate(coluna):
            if indice:
                _seta(pdf, x + largura / 2, y, x + largura / 2, y + 4)
                y += 4
            _caixa_grafo(pdf, x, y, largura, caixa)
            y += _ALTURA_CAIXA
        pontos.append(_Ponto(x + largura / 2, y0, y, pdf.page))
        altura = max(altura, y - y0)
        x += largura + folga
    pdf.set_y(y0 + altura)
    return pontos


def _caixa_grafo(
    pdf: _RelatorioPDF, x: float, y: float, largura: float, caixa: CaixaGrafo
) -> None:
    tinta = tuple(int(canal + (255 - canal) * 0.86) for canal in caixa.cor)
    pdf.set_fill_color(*tinta)
    pdf.set_draw_color(*caixa.cor)
    pdf.set_line_width(0.6)
    pdf.rect(x, y, largura, _ALTURA_CAIXA, style='DF')
    nome = _com_maiuscula(caixa.nome)
    pdf.set_text_color(*_TEXTO)
    pdf.set_font(pdf.fonte, 'B', 9)
    tamanho = 9.0
    while tamanho > _FONTE_MINIMA and pdf.get_string_width(nome) > largura - 4:
        tamanho -= 0.5
        pdf.set_font(pdf.fonte, 'B', tamanho)
    pdf.set_xy(x, y + (_ALTURA_CAIXA - 5) / 2)
    pdf.cell(largura, 5, nome, align='C')
    pdf.set_line_width(0.2)


def _ligar(
    pdf: _RelatorioPDF, origem: list[_Ponto], destino: list[_Ponto]
) -> None:
    if origem[0].pagina != pdf.page:
        return
    if len(origem) == 1:
        for ponto in destino:
            _seta(pdf, origem[0].x, origem[0].base, ponto.x, ponto.topo)
        return
    if len(destino) == 1:
        for ponto in origem:
            _seta(pdf, ponto.x, ponto.base, destino[0].x, destino[0].topo)
        return
    for saida, chegada in zip(origem, destino):
        _seta(pdf, saida.x, saida.base, chegada.x, chegada.topo)


def _seta(
    pdf: _RelatorioPDF, x1: float, y1: float, x2: float, y2: float
) -> None:
    angulo = math.atan2(y2 - y1, x2 - x1)
    tamanho = 1.8
    pdf.set_draw_color(*_SETA_COR)
    pdf.set_fill_color(*_SETA_COR)
    pdf.set_line_width(0.35)
    pdf.line(
        x1,
        y1,
        x2 - tamanho * 0.55 * math.cos(angulo),
        y2 - tamanho * 0.55 * math.sin(angulo),
    )
    asa = 0.45
    pdf.polygon(
        [
            (x2, y2),
            (
                x2 - tamanho * math.cos(angulo - asa),
                y2 - tamanho * math.sin(angulo - asa),
            ),
            (
                x2 - tamanho * math.cos(angulo + asa),
                y2 - tamanho * math.sin(angulo + asa),
            ),
        ],
        style='F',
    )
    pdf.set_line_width(0.2)
