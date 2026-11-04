from pydantic import BaseModel, Field
from typing import Any


class Usuario(BaseModel):
    id: str
    nome: str
    email: str
    equipe: str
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


class ActorMixin(BaseModel):
    actor: Usuario


class CreatePackagePayload(ActorMixin):
    nome: str
    descricao: str = Field(default='', max_length=300)


class CreateRulePayload(ActorMixin):
    nome: str
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)


class SaveRulePayload(ActorMixin):
    jdm: dict[str, Any]
    description: str = Field(min_length=1, max_length=500)
    importante: bool = False


class NomePayload(ActorMixin):
    nome: str
    description: str = Field(min_length=1, max_length=500)


class CreateCategoriaPayload(ActorMixin):
    nome: str
    cor: str


class UpdateCategoriaPayload(ActorMixin):
    nome: str
    novo_nome: str = ''
    cor: str = ''


class DeleteCategoriaPayload(ActorMixin):
    nome: str


class AssignCategoriaPayload(ActorMixin):
    nome: str
    categoria: str = ''


class Categorias(BaseModel):
    categoria_cor: dict[str, str]
    categoria_regra: dict[str, str]


class DeactivatePackagePayload(ActorMixin):
    pass


class ActivatePackagePayload(ActorMixin):
    pass


class ActivateRulePayload(ActorMixin):
    nome: str


class PublishVersionPayload(ActorMixin):
    pass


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
