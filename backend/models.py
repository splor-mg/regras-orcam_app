from pydantic import BaseModel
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
