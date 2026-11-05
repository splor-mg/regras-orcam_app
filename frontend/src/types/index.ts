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

export interface Acessos {
  organizacao: string
  linhas: AcessoLinha[]
  equipes_ativas: string[]
}

export interface Equipe {
  nome: string
  descricao: string
  ativa: boolean
}

export interface Pacote {
  nome: string
  descricao: string
  equipe: Equipe
  ativa: boolean
  latest_version: string
}

export interface Regra {
  nome: string
  pacote: Pacote
  ativa: boolean
  sha: string
}

export interface RegraJDM {
  regra: Regra
  jdm: Record<string, unknown>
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

export interface Categorias {
  categoria_cor: Record<string, string>
  categoria_regra: Record<string, string>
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
