from dataclasses import dataclass, field

from reports.texto import (
    Tabela,
    tabelas_da_decisao,
    texto_condicoes,
    titulo_caminhos,
)

_CORES = (
    (33, 102, 172),
    (196, 98, 28),
    (20, 122, 92),
    (112, 72, 158),
    (150, 48, 72),
    (36, 116, 138),
)


@dataclass
class BlocoTabela:
    nome: str
    tabelas: list[Tabela]


@dataclass
class BlocoReferencia:
    chave: str
    nome: str


@dataclass
class BlocoExpressao:
    nome: str
    linhas: list[tuple[str, str]]
    repassa: bool


@dataclass
class BlocoTexto:
    texto: str


@dataclass
class BlocoCaminho:
    titulo: str
    cor: tuple[int, int, int]
    blocos: list['Bloco'] = field(default_factory=list)


@dataclass
class BlocoDesvio:
    titulo: str
    condicao: str
    caminhos: list[BlocoCaminho]


@dataclass(frozen=True)
class CaixaGrafo:
    nome: str
    cor: tuple[int, int, int]


Bloco = (
    BlocoTabela
    | BlocoReferencia
    | BlocoExpressao
    | BlocoTexto
    | BlocoCaminho
    | BlocoDesvio
)


@dataclass
class RegraDoc:
    nome: str
    grafo: list[list[list[CaixaGrafo]]]
    blocos: list[Bloco]


def montar_regra(jdm: dict, nome: str, ano: int | None = None) -> RegraDoc:
    grafo = _Grafo(jdm, ano)
    return RegraDoc(nome=nome, grafo=grafo.etapas(), blocos=grafo.blocos())


class _Grafo:
    def __init__(self, jdm: dict, ano: int | None = None):
        self.ano = ano
        self.nos = {
            no['id']: no for no in jdm.get('nodes') or [] if no.get('id')
        }
        self.saidas: dict[str, list[dict]] = {}
        for aresta in jdm.get('edges') or []:
            origem = aresta.get('sourceId')
            if origem:
                self.saidas.setdefault(origem, []).append(aresta)
        self._cor = 0
        self._cor_grafo = 0

    def blocos(self) -> list[Bloco]:
        inicio = self._inicio()
        if inicio is None:
            return [BlocoTexto('Esta regra não tem nós.')]
        return self._andar(inicio, set(), set())

    def _inicio(self) -> str | None:
        for no in self.nos.values():
            if no.get('type') == 'inputNode':
                return no['id']
        destinos = {
            aresta.get('targetId')
            for arestas in self.saidas.values()
            for aresta in arestas
        }
        for no_id in self.nos:
            if no_id not in destinos:
                return no_id
        return next(iter(self.nos), None)

    def _andar(
        self, atual: str | None, parar: set[str], vistos: set[str]
    ) -> list[Bloco]:
        blocos: list[Bloco] = []
        while atual and atual not in parar and atual not in vistos:
            vistos.add(atual)
            no = self.nos.get(atual)
            if no is None:
                break
            saidas = self.saidas.get(atual, [])
            if no.get('type') == 'switchNode' or len(saidas) > 1:
                if no.get('type') == 'switchNode':
                    blocos.append(self._desvio(no, saidas, parar))
                else:
                    blocos.extend(self._ramos(saidas, parar))
                atual = self._encontro([
                    aresta.get('targetId') for aresta in saidas
                ])
                continue
            bloco = _bloco_de(no, self.ano)
            if bloco is not None:
                blocos.append(bloco)
            if len(saidas) != 1:
                break
            atual = saidas[0].get('targetId')
        return blocos

    def etapas(self) -> list[list[list[CaixaGrafo]]]:
        atual = self._inicio()
        vistos: set[str] = set()
        linhas: list[list[list[CaixaGrafo]]] = []
        while atual and atual not in vistos:
            no = self.nos.get(atual)
            if no is None:
                break
            saidas = self.saidas.get(atual, [])
            if no.get('type') == 'switchNode' or len(saidas) > 1:
                linhas.append([[self._caixa(atual)]])
                vistos.add(atual)
                alvos = _alvos(no, saidas)
                encontro = self._encontro(alvos)
                limite = {encontro} if encontro else set()
                colunas = [
                    self._coluna(alvo, limite, vistos) for alvo in alvos
                ]
                colunas = [coluna for coluna in colunas if coluna]
                if colunas:
                    linhas.append(colunas)
                atual = encontro
                continue
            linhas.append([[self._caixa(atual)]])
            vistos.add(atual)
            if len(saidas) != 1:
                break
            atual = saidas[0].get('targetId')
        return linhas

    def _ramos(
        self, saidas: list[dict], parar: set[str]
    ) -> list[BlocoCaminho]:
        encontro = self._encontro([
            aresta.get('targetId') for aresta in saidas
        ])
        limite = parar | ({encontro} if encontro else set())
        caminhos = []
        for aresta in saidas:
            alvo = aresta.get('targetId')
            nome = self.nos.get(alvo, {}).get('name') or alvo or 'enlace'
            caminhos.append(
                BlocoCaminho(
                    titulo=f'caminho {nome}',
                    cor=self._proxima_cor(),
                    blocos=self._andar(alvo, limite, set()),
                )
            )
        return caminhos

    def _desvio(
        self, no: dict, saidas: list[dict], parar: set[str]
    ) -> BlocoDesvio:
        por_alca = {
            aresta.get('sourceHandle'): aresta.get('targetId')
            for aresta in saidas
        }
        frases = list(no.get('content', {}).get('statements') or [])
        frases.sort(
            key=lambda item: bool((item.get('condition') or '').strip())
        )
        encontro = self._encontro(list(por_alca.values()))
        limite = parar | ({encontro} if encontro else set())
        pares: list[tuple[str, str]] = []
        caminhos = []
        for frase in frases:
            ident = frase.get('id') or ''
            pares.append((ident, frase.get('condition') or ''))
            alvo = por_alca.get(ident)
            internos: list[Bloco] = []
            if alvo:
                internos = self._andar(alvo, limite, set())
            else:
                internos = [BlocoTexto('Este caminho não liga a nenhum nó.')]
            caminhos.append(
                BlocoCaminho(
                    titulo=f'caminho {ident}' if ident else 'caminho',
                    cor=self._proxima_cor(),
                    blocos=internos,
                )
            )
        return BlocoDesvio(
            titulo_caminhos([ident for ident, _condicao in pares]),
            texto_condicoes(pares),
            caminhos,
        )

    def _coluna(
        self, inicio: str, limite: set[str], vistos: set[str]
    ) -> list[CaixaGrafo]:
        coluna = []
        atual: str | None = inicio
        locais: set[str] = set()
        while (
            atual
            and atual not in limite
            and atual not in locais
            and atual not in vistos
        ):
            locais.add(atual)
            vistos.add(atual)
            coluna.append(self._caixa(atual))
            proximas = self.saidas.get(atual, [])
            if len(proximas) != 1:
                break
            atual = proximas[0].get('targetId')
        return coluna

    def _caixa(self, no_id: str) -> CaixaGrafo:
        no = self.nos.get(no_id, {})
        cor = _CORES[self._cor_grafo % len(_CORES)]
        self._cor_grafo += 1
        return CaixaGrafo(no.get('name') or no_id, cor)

    def _encontro(self, inicios: list[str | None]) -> str | None:
        partes = [inicio for inicio in inicios if inicio]
        if not partes[1:]:
            return None
        mapas = [self._distancias(inicio) for inicio in partes]
        comum = set(mapas[0])
        for mapa in mapas[1:]:
            comum &= set(mapa)
        if not comum:
            return None
        return min(comum, key=lambda no: sum(mapa[no] for mapa in mapas))

    def _distancias(self, inicio: str) -> dict[str, int]:
        dist = {inicio: 0}
        fila = [inicio]
        while fila:
            atual = fila.pop(0)
            for aresta in self.saidas.get(atual, []):
                destino = aresta.get('targetId')
                if not destino or destino in dist:
                    continue
                dist[destino] = dist[atual] + 1
                fila.append(destino)
        return dist

    def _proxima_cor(self) -> tuple[int, int, int]:
        cor = _CORES[self._cor % len(_CORES)]
        self._cor += 1
        return cor


def _alvos(no: dict, saidas: list[dict]) -> list[str]:
    if no.get('type') != 'switchNode':
        return [alvo for aresta in saidas if (alvo := aresta.get('targetId'))]
    por_alca = {
        aresta.get('sourceHandle'): aresta.get('targetId') for aresta in saidas
    }
    frases = list(no.get('content', {}).get('statements') or [])
    frases.sort(key=lambda item: bool((item.get('condition') or '').strip()))
    return [
        alvo for frase in frases if (alvo := por_alca.get(frase.get('id')))
    ]


def _bloco_de(no: dict, ano: int | None = None) -> Bloco | None:
    tipo = no.get('type')
    nome = no.get('name') or no.get('id') or 'nó'
    content = no.get('content') or {}
    if tipo in {'inputNode', 'outputNode'}:
        return None
    if tipo == 'decisionTableNode':
        return BlocoTabela(nome, tabelas_da_decisao(content, ano))
    if tipo == 'decisionNode':
        chave = content.get('key') or nome
        return BlocoReferencia(str(chave), nome)
    if tipo == 'expressionNode':
        linhas = [
            (item.get('key') or '', item.get('value') or '')
            for item in content.get('expressions') or []
        ]
        return BlocoExpressao(
            nome, linhas, bool(content.get('passThrough', True))
        )
    return BlocoTexto(f'Nó {tipo or "desconhecido"}: {nome}.')
