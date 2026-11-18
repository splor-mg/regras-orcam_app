from load.helpers import GitHubError
from models import Regra

_MOTIVOS = {
    401: 'não foi possível autenticar',
    403: 'não há permissão para ler o repositório',
    404: 'o conteúdo não foi encontrado',
    408: 'a conexão falhou',
    504: 'a conexão falhou',
}
_MOTIVO_PADRAO = 'não foi possível concluir a leitura'


def detalhe_github(exc: GitHubError, acao: str) -> str:
    motivo = _MOTIVOS.get(exc.status, _MOTIVO_PADRAO)
    return f'Erro de acesso ao GitHub ao {acao}: {motivo}.'


def regra_citada(regras: list[Regra], exc: GitHubError) -> str | None:
    texto = str(exc)
    for regra in regras:
        if regra.sha and regra.sha in texto:
            return regra.nome
    if len(regras) == 1:
        return regras[0].nome
    return None


def erro_de_leitura(regras: list[Regra], uma: str, varias: str) -> str:
    if len(regras) == 1:
        return uma.format(nome=regras[0].nome)
    return varias
