import re
from dataclasses import dataclass

_ATE = re.compile(r'^<=\s*(\d{4})$')
_DE = re.compile(r'^>=\s*(\d{4})$')
_ANTES = re.compile(r'^<\s*(\d{4})$')
_DEPOIS = re.compile(r'^>\s*(\d{4})$')
_LISTA = re.compile(r'^\d{4}(\s*,\s*\d{4})*$')
_DIFERENTE = re.compile(r'!=\s*"?([^"\s]+)"?')
_PREFIXO = re.compile(r'startsWith\(\s*\$\s*,\s*"([^"]*)"\s*\)')
_NULO = re.compile(r'^([A-Za-z_][\w]*)\s*(!=|==)\s*null$')


@dataclass(frozen=True)
class Intervalo:
    inicio: int | None
    fim: int | None
    avulsos: frozenset[int] | None = None

    def cobre(self, ano: int) -> bool:
        if self.avulsos is not None:
            return ano in self.avulsos
        if self.inicio is not None and ano < self.inicio:
            return False
        if self.fim is not None and ano > self.fim:
            return False
        return True

    def marcos(self) -> set[int]:
        if self.avulsos is not None:
            return set(self.avulsos)
        marcas: set[int] = set()
        if self.inicio is not None:
            marcas.add(self.inicio)
        if self.fim is not None:
            marcas.add(self.fim)
        return marcas


@dataclass(frozen=True)
class Tabela:
    ano: str | None
    colunas: list[str]
    linhas: list[list[str]]
    notas: list[str]


def titulo_caminhos(identificadores: list[str]) -> str:
    nomes = [
        f'caminho {ident}' if ident else 'caminho' for ident in identificadores
    ]
    if not nomes:
        return 'caminho'
    return _junta(nomes, 'e')


def texto_condicoes(pares: list[tuple[str, str]]) -> str:
    especificas = []
    demais = []
    for ident, condicao in pares:
        nome = ident or 'caminho'
        texto = condicao.strip()
        casou = _NULO.match(texto)
        if not texto:
            demais.append(f'Nos demais casos, aciona o caminho {nome}.')
        elif casou and casou.group(2) == '!=':
            especificas.append(
                f'Se o campo {casou.group(1)} estiver preenchido, '
                f'aciona o caminho {nome}.'
            )
        elif casou and casou.group(2) == '==':
            especificas.append(
                f'Se o campo {casou.group(1)} não estiver preenchido, '
                f'aciona o caminho {nome}.'
            )
        else:
            especificas.append(f'Se {texto}, aciona o caminho {nome}.')
    return ' '.join(especificas + demais)


def traduz_celula(valor: str) -> str:
    texto = valor.strip()
    baixo = texto.lower()
    prefixos = _PREFIXO.findall(texto)
    if not texto:
        resultado = 'qualquer'
    elif baixo == 'true':
        resultado = 'verdadeiro'
    elif baixo == 'false':
        resultado = 'falso'
    elif prefixos and 'startsWith' in texto:
        resultado = 'começa com ' + _junta_com(prefixos)
    elif _so_diferente(texto):
        partes = [item.strip('"') for item in _DIFERENTE.findall(texto)]
        resultado = 'diferente de ' + _junta(partes, 'e')
    elif ',' in texto and not re.search(r'[<>=!]', texto):
        partes = [item.strip() for item in texto.split(',') if item.strip()]
        resultado = _junta(partes, 'ou')
    else:
        resultado = texto
    return resultado


def tabelas_da_decisao(content: dict, ano: int | None = None) -> list[Tabela]:
    entradas = _campos(content.get('inputs'))
    saidas = _campos(content.get('outputs'))
    regras = list(content.get('rules') or [])
    regras = _sem_sobra(regras, entradas, saidas)
    tem_ano = any(chave == 'ano' for chave, _nome in entradas)
    if not regras:
        if ano is not None and tem_ano:
            return [Tabela(str(ano), [], [], [])]
        return [Tabela(None, [], [], [])]
    if not tem_ano:
        return [_montar(None, regras, entradas, saidas)]
    return _por_ano(regras, entradas, saidas, ano)


def _campos(itens: list | None) -> list[tuple[str, str]]:
    campos = []
    for item in itens or []:
        chave = item.get('id') or item.get('field') or ''
        nome = item.get('name') or item.get('field') or chave
        if chave:
            campos.append((chave, nome))
    return campos


def _sem_sobra(
    regras: list[dict],
    entradas: list[tuple[str, str]],
    saidas: list[tuple[str, str]],
) -> list[dict]:
    if not regras or not _so_falso(regras[-1], entradas, saidas):
        return regras
    return regras[:-1]


def _so_falso(
    regra: dict,
    entradas: list[tuple[str, str]],
    saidas: list[tuple[str, str]],
) -> bool:
    for chave, _nome in entradas:
        if str(regra.get(chave) or '').strip():
            return False
    valores = [
        str(regra.get(chave) or '').strip().lower() for chave, _nome in saidas
    ]
    return bool(valores) and all(valor == 'false' for valor in valores)


def _por_ano(
    regras: list[dict],
    entradas: list[tuple[str, str]],
    saidas: list[tuple[str, str]],
    ano: int | None = None,
) -> list[Tabela]:
    lidas: list[tuple[dict, Intervalo]] = []
    soltas: list[tuple[str, dict]] = []
    for regra in regras:
        bruto = str(regra.get('ano') or '').strip()
        intervalo = _parse_ano(bruto)
        if intervalo is None:
            soltas.append((bruto, regra))
        else:
            lidas.append((regra, intervalo))
    tabelas = _fatias(lidas, entradas, saidas, ano)
    if ano is not None:
        if tabelas:
            return tabelas
        return [Tabela(str(ano), [], [], [])]
    grupos: dict[str, list[dict]] = {}
    for bruto, regra in soltas:
        grupos.setdefault(bruto, []).append(regra)
    for bruto, linhas in grupos.items():
        tabelas.append(_montar(bruto or 'Ano', linhas, entradas, saidas))
    if tabelas:
        return tabelas
    return [_montar(None, regras, entradas, saidas)]


def _fatias(
    lidas: list[tuple[dict, Intervalo]],
    entradas: list[tuple[str, str]],
    saidas: list[tuple[str, str]],
    ano: int | None = None,
) -> list[Tabela]:
    if not lidas:
        return []
    marcos: set[int] = set()
    for _regra, intervalo in lidas:
        marcos |= intervalo.marcos()
    if not marcos:
        linhas = [regra for regra, _intervalo in lidas]
        return [_montar(None, linhas, entradas, saidas)]
    lo, hi = min(marcos), max(marcos)
    pontos = _pontos(lidas, lo, hi)
    tabelas = []
    for ids, marcas in _grupos(pontos):
        if ano is not None and not _grupo_cobre(marcas, ano, lo, hi):
            continue
        titulo = _rotulo_fatia(marcas, lo, hi)
        linhas = [lidas[indice][0] for indice in ids]
        tabelas.append(_montar(titulo, linhas, entradas, saidas))
    return tabelas


def _grupo_cobre(
    marcas: list[tuple[int, str]], ano: int, lo: int, hi: int
) -> bool:
    for valor, tipo in marcas:
        if tipo == 'meio' and valor == ano:
            return True
        if tipo == 'antes' and ano < lo:
            return True
        if tipo == 'depois' and ano > hi:
            return True
    return False


def _pontos(
    lidas: list[tuple[dict, Intervalo]], lo: int, hi: int
) -> list[tuple[int, tuple[int, ...], str]]:
    def ids_em(ano: int) -> tuple[int, ...]:
        return tuple(
            indice
            for indice, (_regra, intervalo) in enumerate(lidas)
            if intervalo.cobre(ano)
        )

    pontos = [(lo - 1, ids_em(lo - 1), 'antes')]
    pontos.extend((ano, ids_em(ano), 'meio') for ano in range(lo, hi + 1))
    pontos.append((hi + 1, ids_em(hi + 1), 'depois'))
    return pontos


def _grupos(
    pontos: list[tuple[int, tuple[int, ...], str]],
) -> list[tuple[tuple[int, ...], list[tuple[int, str]]]]:
    grupos: list[tuple[tuple[int, ...], list[tuple[int, str]]]] = []
    atual: tuple[int, ...] | None = None
    marcas: list[tuple[int, str]] = []
    for ano, ids, tipo in pontos:
        if not ids:
            if atual is not None:
                grupos.append((atual, marcas))
            atual = None
            marcas = []
            continue
        if ids == atual:
            marcas.append((ano, tipo))
            continue
        if atual is not None:
            grupos.append((atual, marcas))
        atual = ids
        marcas = [(ano, tipo)]
    if atual is not None:
        grupos.append((atual, marcas))
    return grupos


def _rotulo_fatia(marcas: list[tuple[int, str]], lo: int, hi: int) -> str:
    tipos = {tipo for _ano, tipo in marcas}
    meio = [ano for ano, tipo in marcas if tipo == 'meio']
    aberto_antes = 'antes' in tipos
    aberto_depois = 'depois' in tipos
    if not meio and aberto_antes:
        return f'Até {lo - 1}'
    if not meio and aberto_depois:
        return f'{hi + 1} em diante'
    if aberto_antes:
        return f'Até {meio[-1]}'
    if aberto_depois:
        return f'{meio[0]} em diante'
    return _junta_anos(meio)


def _junta_anos(anos: list[int]) -> str:
    return _junta([str(ano) for ano in anos], 'ou')


def _montar(
    titulo: str | None,
    regras: list[dict],
    entradas: list[tuple[str, str]],
    saidas: list[tuple[str, str]],
) -> Tabela:
    usadas = _colunas_usadas(regras, entradas, saidas)
    if not usadas:
        return Tabela(titulo, ['Condição'], [['sempre, neste ano']], [])
    linhas = [
        [traduz_celula(str(regra.get(chave) or '')) for chave, _nome in usadas]
        for regra in regras
    ]
    colunas = [nome for _chave, nome in usadas]
    return Tabela(titulo, colunas, linhas, [])


def _colunas_usadas(
    regras: list[dict],
    entradas: list[tuple[str, str]],
    saidas: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    usadas = []
    for chave, nome in entradas:
        if chave == 'ano':
            continue
        if any(str(regra.get(chave) or '').strip() for regra in regras):
            usadas.append((chave, nome))
    for chave, nome in saidas:
        valores = [
            str(regra.get(chave) or '').strip().lower() for regra in regras
        ]
        if any(valor and valor != 'true' for valor in valores):
            usadas.append((chave, nome))
    return usadas


def _parse_ano(valor: str) -> Intervalo | None:
    if not valor:
        return Intervalo(None, None)
    casou = _ATE.match(valor) or _ANTES.match(valor)
    if casou and valor.startswith('<'):
        ano = int(casou.group(1))
        fim = ano if valor.startswith('<=') else ano - 1
        return Intervalo(None, fim)
    casou = _DE.match(valor) or _DEPOIS.match(valor)
    if casou and valor.startswith('>'):
        ano = int(casou.group(1))
        inicio = ano if valor.startswith('>=') else ano + 1
        return Intervalo(inicio, None)
    if _LISTA.match(valor):
        anos = frozenset(int(item) for item in re.findall(r'\d{4}', valor))
        return Intervalo(None, None, anos)
    return None


def _so_diferente(texto: str) -> bool:
    if '!=' not in texto:
        return False
    resto = _DIFERENTE.sub('', texto)
    resto = re.sub(r'\band\b', '', resto)
    return not resto.strip()


def _junta(partes: list[str], conjuncao: str) -> str:
    if not partes[1:]:
        return partes[0]
    inicio = ', '.join(partes[:-1])
    return f'{inicio} {conjuncao} {partes[-1]}'


def _junta_com(prefixos: list[str]) -> str:
    if len(prefixos) == 1:
        return prefixos[0]
    return prefixos[0] + ''.join(f' ou com {item}' for item in prefixos[1:])
