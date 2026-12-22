from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Entrada(BaseModel):
    model_config = ConfigDict(extra='forbid')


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


class CreatePackagePayload(_Entrada):
    nome: str = Field(max_length=80)
    descricao: str = Field(default='', max_length=500)


class CreateRulePayload(_Entrada):
    nome: str = Field(max_length=80)
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)
    descricao: str = Field(default='', max_length=500)
    notas: str = Field(default='', max_length=20000)


class SaveRulePayload(_Entrada):
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)
    importante: bool = False
    descricao: str | None = Field(default=None, max_length=500)
    notas: str | None = Field(default=None, max_length=20000)


class PublishVersionPayload(_Entrada):
    bump: Literal['major', 'patch'] = 'patch'


class NomePayload(_Entrada):
    nome: str = Field(max_length=80)
    description: str = Field(min_length=1, max_length=500)


class CreateEtiquetaPayload(_Entrada):
    nome: str = Field(max_length=80)
    cor: str


class UpdateEtiquetaPayload(_Entrada):
    nome: str = Field(max_length=80)
    novo_nome: str = Field(default='', max_length=80)
    cor: str = ''


class DeleteEtiquetaPayload(_Entrada):
    nome: str = Field(max_length=80)


class AssignEtiquetaPayload(_Entrada):
    nome: str = Field(max_length=80)
    etiqueta: str = ''


class Etiquetas(BaseModel):
    etiqueta_cor: dict[str, str]
    etiqueta_regra: dict[str, str]


class CreateTeamPayload(_Entrada):
    nome: str = Field(max_length=80)
    descricao: str = Field(default='', max_length=500)


class UpdateTeamPayload(_Entrada):
    nome: str = Field(max_length=80)
    descricao: str = Field(default='', max_length=500)


class UpdatePackagePayload(_Entrada):
    nome: str = Field(max_length=80)
    descricao: str = Field(default='', max_length=500)


class RenameRulePayload(_Entrada):
    nome: str = Field(max_length=80)


class AcessoLinha(_Entrada):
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


class SalvarAcessosPayload(_Entrada):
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
