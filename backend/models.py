from typing import Any, Literal

from pydantic import BaseModel, Field


class Usuario(BaseModel):
    id: str
    nome: str
    email: str
    login: str = ''
    equipes: list[str] = Field(default_factory=list)
    admin: bool


class Equipe(BaseModel):
    nome: str
    descricao: str
    ativa: bool


class Pacote(BaseModel):
    nome: str
    descricao: str
    equipe: Equipe
    ativa: bool
    latest_version: str


class Regra(BaseModel):
    nome: str
    pacote: Pacote
    ativa: bool
    sha: str


class RegraJDM(BaseModel):
    regra: Regra
    jdm: dict[str, Any]


class CreatePackagePayload(BaseModel):
    nome: str
    descricao: str = Field(default='', max_length=300)


class CreateRulePayload(BaseModel):
    nome: str
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)


class SaveRulePayload(BaseModel):
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)
    importante: bool = False


class PublishVersionPayload(BaseModel):
    bump: Literal['major', 'patch'] = 'patch'


class NomePayload(BaseModel):
    nome: str
    description: str = Field(min_length=1, max_length=500)


class CreateCategoriaPayload(BaseModel):
    nome: str
    cor: str


class UpdateCategoriaPayload(BaseModel):
    nome: str
    novo_nome: str = ''
    cor: str = ''


class DeleteCategoriaPayload(BaseModel):
    nome: str


class AssignCategoriaPayload(BaseModel):
    nome: str
    categoria: str = ''


class Categorias(BaseModel):
    categoria_cor: dict[str, str]
    categoria_regra: dict[str, str]


class ActivateRulePayload(BaseModel):
    nome: str


class CreateTeamPayload(BaseModel):
    nome: str
    descricao: str = Field(default='', max_length=300)


class AcessoLinha(BaseModel):
    id: int
    rotulo: str = ''
    equipes: list[str] = Field(default_factory=list)


class AcessosResposta(BaseModel):
    organizacao: str
    linhas: list[AcessoLinha]
    equipes_ativas: list[str]


class SalvarAcessosPayload(BaseModel):
    linhas: list[AcessoLinha]


class ChangelogEntry(BaseModel):
    version: str = ''
    date: str
    author: str
    type: str
    target: str
    description: str


class ChangelogGroup(BaseModel):
    version: str
    entries: list[ChangelogEntry]


class MutationResult(BaseModel):
    version: str
    regra: Regra | None = None
