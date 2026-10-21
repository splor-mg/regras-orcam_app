from dataclasses import dataclass
from time import monotonic
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from load import (
    load_jdm_from_git,
    load_package_rules,
    load_packages,
    load_repo,
    load_rules,
    load_teams,
    versions_by_package,
)
from models import Equipe, Pacote, Regra, RegraJDM

app = FastAPI()

origins = [
    "http://localhost:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TTL_SEGUNDOS = 60
_catalogo: "Catalogo | None" = None
_historico: dict[tuple[str, str, str], list[Regra]] = {}
_catalogo_jdm: dict[str, dict[str, Any]] = {}

@dataclass
class Catalogo:
    tree: list[dict[str, Any]]
    equipes: list[Equipe]
    pacotes: list[Pacote]
    regras: list[Regra]
    versoes: dict[str, list[str]]
    carregado_em: float


def catalogo() -> Catalogo:
    global _catalogo
    agora = monotonic()
    if _catalogo is not None and agora - _catalogo.carregado_em < TTL_SEGUNDOS:
        return _catalogo
    settings = get_settings()
    tree = load_repo(settings.source_repo)["tree"]
    equipes = load_teams(tree)
    versoes = versions_by_package(tree)
    mais_recentes = {
        nome: itens[0] for nome, itens in versoes.items() if itens
    }
    pacotes = load_packages(tree, equipes, mais_recentes)
    regras = load_rules(tree, pacotes)
    _catalogo = Catalogo(tree, equipes, pacotes, regras, versoes, agora)
    return _catalogo


def _pacote(dados: Catalogo, team_name: str, package_name: str) -> Pacote:
    if not any(equipe.nome == team_name for equipe in dados.equipes):
        raise HTTPException(status_code=404, detail="Equipe não encontrada")
    for pacote in dados.pacotes:
        if pacote.nome == package_name and pacote.equipe.nome == team_name:
            return pacote
    raise HTTPException(status_code=404, detail="Pacote não encontrado")


def _regras_ativas(regras: list[Regra], pacote: Pacote) -> list[Regra]:
    return [
        regra
        for regra in regras
        if regra.pacote.nome == pacote.nome
        and regra.pacote.equipe.nome == pacote.equipe.nome
        and regra.ativa
    ]


def regras_da_versao(
    dados: Catalogo, pacote: Pacote, versao: str
) -> list[Regra]:
    chave = (pacote.equipe.nome, pacote.nome, versao)
    if chave in _historico:
        return _historico[chave]
    try:
        regras = load_package_rules(dados.tree, pacote, versao)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    ativas = _regras_ativas(regras, pacote)
    _historico[chave] = ativas
    return ativas

def _regra(regras: list[Regra], rule_name: str) -> Regra:
    for regra in regras:
        if regra.nome == rule_name:
            return regra
    raise HTTPException(status_code=404, detail="Regra não encontrada")


def _catalogo_jdm_by_sha(regra: Regra) -> dict[str, Any]:
    if regra.sha in _catalogo_jdm:
        return _catalogo_jdm[regra.sha]
    jdm = load_jdm_from_git(get_settings().source_repo, regra)
    _catalogo_jdm[regra.sha] = jdm
    return jdm


@app.get("/teams", response_model=list[Equipe])
def get_teams():
    return catalogo().equipes


@app.get("/teams/{team_name}", response_model=list[Pacote])
def get_packages(team_name: str):
    dados = catalogo()
    if not any(equipe.nome == team_name for equipe in dados.equipes):
        raise HTTPException(status_code=404, detail="Equipe não encontrada")
    return [pacote for pacote in dados.pacotes if pacote.equipe.nome == team_name]


@app.get("/teams/{team_name}/{package_name}", response_model=list[Regra])
def get_rules(team_name: str, package_name: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    return _regras_ativas(dados.regras, pacote)


@app.get(
    "/teams/{team_name}/{package_name}/versions",
    response_model=list[str],
)
def get_package_versions(team_name: str, package_name: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    return dados.versoes.get(pacote.nome, [])


@app.get(
    "/teams/{team_name}/{package_name}/{version}",
    response_model=list[Regra],
)
def get_rules_by_version(team_name: str, package_name: str, version: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    return regras_da_versao(dados, pacote, version)


@app.get(
    "/teams/{team_name}/{package_name}/{version}/{rule_name}",
    response_model=RegraJDM,
)
def get_rule_page(
    team_name: str,
    package_name: str,
    version: str,
    rule_name: str,
):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    regras = regras_da_versao(dados, pacote, version)
    regra = _regra(regras, rule_name)
    return RegraJDM(regra=regra, jdm=_catalogo_jdm_by_sha(regra))



if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)