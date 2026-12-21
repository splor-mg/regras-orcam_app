import type { ReactNode } from 'react'

export interface Usuario {
  id: string
  nome: string
  email: string
  login: string
  equipes: string[]
  admin: boolean
}

export interface AcessoLinha {
  id: number
  rotulo: string
  equipes: string[]
}

export interface EquipeOpcao {
  id: string
  nome: string
}

export interface Acessos {
  organizacao: string
  linhas: AcessoLinha[]
  equipes_ativas: EquipeOpcao[]
}

export interface Equipe {
  id: string
  nome: string
  descricao: string
  ativa: boolean
}

export interface Pacote {
  id: string
  nome: string
  descricao: string
  equipe: Equipe
  ativa: boolean
  latest_version: string
  source_url: string
}

export interface Regra {
  nome: string
  pacote: Pacote
  ativa: boolean
  sha: string
  descricao: string
}

export interface RegraJDM {
  regra: Regra
  jdm: Record<string, unknown>
  notas: string
}

export interface ChangelogEntry {
  version?: string
  date: string
  author: string
  type: string
  target: string
  description: string
}

export interface ChangelogGroup {
  version: string
  entries: ChangelogEntry[]
}

export interface Etiquetas {
  etiqueta_cor: Record<string, string>
  etiqueta_regra: Record<string, string>
}

export type RuleMode = 'view' | 'edit'

export type ItemStatus = 'active' | 'inactive'

export type ItemAction = {
  label: string
  icon: ReactNode
  onClick: () => void
  show: boolean
  tone?: 'default' | 'danger'
}
