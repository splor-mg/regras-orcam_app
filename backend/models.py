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
    id: str
    nome: str
    descricao: str
    ativa: bool


class Pacote(BaseModel):
    id: str
    nome: str
    descricao: str
    equipe: Equipe
    ativa: bool
    latest_version: str
    source_url: str = ''


class Regra(BaseModel):
    nome: str
    pacote: Pacote
    ativa: bool
    sha: str
    descricao: str = ''


class RegraJDM(BaseModel):
    regra: Regra
    jdm: dict[str, Any]
    notas: str = ''


class CreatePackagePayload(BaseModel):
    nome: str
    descricao: str = Field(default='', max_length=500)


class CreateRulePayload(BaseModel):
    nome: str
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)
    descricao: str = Field(default='', max_length=500)
    notas: str = Field(default='', max_length=20000)


class SaveRulePayload(BaseModel):
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)
    importante: bool = False
    descricao: str | None = Field(default=None, max_length=500)
    notas: str | None = Field(default=None, max_length=20000)


class PublishVersionPayload(BaseModel):
    bump: Literal['major', 'patch'] = 'patch'


class NomePayload(BaseModel):
    nome: str
    description: str = Field(min_length=1, max_length=500)


class CreateEtiquetaPayload(BaseModel):
    nome: str
    cor: str


class UpdateEtiquetaPayload(BaseModel):
    nome: str
    novo_nome: str = ''
    cor: str = ''


class DeleteEtiquetaPayload(BaseModel):
    nome: str


class AssignEtiquetaPayload(BaseModel):
    nome: str
    etiqueta: str = ''


class Etiquetas(BaseModel):
    etiqueta_cor: dict[str, str]
    etiqueta_regra: dict[str, str]


class CreateTeamPayload(BaseModel):
    nome: str
    descricao: str = Field(default='', max_length=500)


class UpdateTeamPayload(BaseModel):
    nome: str
    descricao: str = Field(default='', max_length=500)


class UpdatePackagePayload(BaseModel):
    nome: str
    descricao: str = Field(default='', max_length=500)


class RenameRulePayload(BaseModel):
    nome: str


class AcessoLinha(BaseModel):
    id: int
    rotulo: str = ''
    equipes: list[str] = Field(default_factory=list)


class EquipeOpcao(BaseModel):
    id: str
    nome: str


class AcessosResposta(BaseModel):
    organizacao: str
    linhas: list[AcessoLinha]
    equipes_ativas: list[EquipeOpcao]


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


class RevisaoCatalogo(BaseModel):
    revision: int | None
