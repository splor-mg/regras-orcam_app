from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser
from typing import Any

NOTAS_MAX = 20000

HIGHLIGHTS = {
    'hl-amarelo': '#ffe08a',
    'hl-verde': '#b7e4c7',
    'hl-azul': '#b8d4f0',
    'hl-rosa': '#f5c2d0',
    'hl-laranja': '#f5d0a9',
}

_SKIP_TAGS = {'script', 'style', 'iframe', 'object', 'noscript'}
_VOID_TAGS = {'br'}
_BLOCK_TAGS = {'p', 'div'}
_COLOR_RE = re.compile(
    r'^(?:#([0-9a-f]{3}|[0-9a-f]{6})|'
    r'rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\))$'
)
_HEX_TO_CLASS = {cor: classe for classe, cor in HIGHLIGHTS.items()}
_RGB_TO_CLASS = {
    tuple(int(cor[i : i + 2], 16) for i in (1, 3, 5)): classe
    for classe, cor in HIGHLIGHTS.items()
}
_HEX_CURTO = 3
_CANAL_MAX = 255


def _attrs(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
    saida: dict[str, str] = {}
    for nome, valor in attrs:
        if valor is None:
            continue
        saida[nome.lower()] = valor
    return saida


def _estilo(bruto: str) -> dict[str, str]:
    saida: dict[str, str] = {}
    for parte in bruto.split(';'):
        if ':' not in parte:
            continue
        chave, valor = parte.split(':', 1)
        saida[chave.strip().lower()] = valor.strip().lower()
    return saida


def _normalizar_hex(valor: str) -> str | None:
    match = _COLOR_RE.match(valor.replace(' ', ''))
    if match is None:
        return None
    curto = match.group(1)
    r, g, b = match.group(2), match.group(3), match.group(4)
    if curto is not None:
        if len(curto) == _HEX_CURTO:
            return '#' + ''.join(ch * 2 for ch in curto)
        return f'#{curto}'
    canais = (int(r), int(g), int(b))
    if any(canal > _CANAL_MAX for canal in canais):
        return None
    return '#{:02x}{:02x}{:02x}'.format(*canais)


def _classe_highlight(attrs: dict[str, str], estilo: dict[str, str]) -> str:
    for classe in attrs.get('class', '').split():
        if classe in HIGHLIGHTS:
            return classe
    fundo = estilo.get('background-color') or estilo.get('background') or ''
    hex_cor = _normalizar_hex(fundo)
    if hex_cor is None:
        return ''
    if hex_cor in _HEX_TO_CLASS:
        return _HEX_TO_CLASS[hex_cor]
    rgb = tuple(int(hex_cor[i : i + 2], 16) for i in (1, 3, 5))
    return _RGB_TO_CLASS.get(rgb, '')


def _e_negrito(tag: str, estilo: dict[str, str]) -> bool:
    if tag in {'b', 'strong'}:
        return True
    peso = estilo.get('font-weight', '')
    return peso in {'bold', 'bolder', '700', '800', '900'}


def _e_italico(tag: str, estilo: dict[str, str]) -> bool:
    if tag in {'i', 'em'}:
        return True
    return estilo.get('font-style') == 'italic'


def _e_sublinhado(tag: str, estilo: dict[str, str]) -> bool:
    if tag == 'u':
        return True
    deco = estilo.get('text-decoration', '') + estilo.get(
        'text-decoration-line', ''
    )
    return 'underline' in deco


class _NotasParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self.pilha: list[list[str]] = []
        self.pular = 0

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        nome = tag.lower()
        if nome in _SKIP_TAGS:
            self.pular += 1
            self.pilha.append([])
            return
        if self.pular:
            self.pilha.append([])
            return
        if nome in _VOID_TAGS:
            self.partes.append('<br>')
            return
        saida = _tags_de_abertura(nome, _attrs(attrs))
        for item in saida:
            self.partes.append(f'<{item}>')
        self.pilha.append(saida)

    def handle_endtag(self, tag: str) -> None:
        nome = tag.lower()
        if nome in _VOID_TAGS:
            return
        if nome in _SKIP_TAGS and self.pular:
            self.pular -= 1
        if not self.pilha:
            return
        for item in reversed(self.pilha.pop()):
            fecha = item.split(' ', 1)[0]
            self.partes.append(f'</{fecha}>')

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if tag.lower() in _VOID_TAGS and not self.pular:
            self.partes.append('<br>')

    def handle_data(self, data: str) -> None:
        if self.pular or not data:
            return
        self.partes.append(escape(data, quote=False))

    def close(self) -> None:
        super().close()
        while self.pilha:
            for item in reversed(self.pilha.pop()):
                fecha = item.split(' ', 1)[0]
                self.partes.append(f'</{fecha}>')


def _tags_de_abertura(tag: str, attrs: dict[str, str]) -> list[str]:
    estilo = _estilo(attrs.get('style', ''))
    saida: list[str] = []
    if tag in _BLOCK_TAGS:
        saida.append('p')
    if _e_negrito(tag, estilo):
        saida.append('strong')
    if _e_italico(tag, estilo):
        saida.append('em')
    if _e_sublinhado(tag, estilo):
        saida.append('u')
    destaque = _classe_highlight(attrs, estilo)
    if destaque and tag in {'mark', 'span', 'font'}:
        saida.append(f'mark class="{destaque}"')
    elif tag == 'mark':
        saida.append('mark class="hl-amarelo"')
    return saida


def _texto_visivel(html: str) -> str:
    sem_tags = re.sub(r'<[^>]+>', '', html)
    return sem_tags.replace('&nbsp;', ' ').replace('\xa0', ' ').strip()


def sanitizar_notas(bruto: Any) -> str:
    texto = str(bruto or '')
    if not texto.strip():
        return ''
    parser = _NotasParser()
    parser.feed(texto)
    parser.close()
    html = ''.join(parser.partes).strip()
    html = re.sub(r'(?:<p>\s*</p>)+', '', html)
    html = re.sub(r'(?:<br>)+$', '', html).strip()
    if not _texto_visivel(html):
        return ''
    return html


def notas_do_mapa(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    saida: dict[str, str] = {}
    for nome, texto in raw.items():
        if not isinstance(nome, str) or not nome:
            continue
        notas = sanitizar_notas(texto)
        if notas:
            saida[nome] = notas
    return saida
