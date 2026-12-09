import type { ReactNode } from 'react'
import { IconBack } from './icons'
import './PageHeader.css'

type PageHeaderProps = {
  title: string
  subtitle?: ReactNode
  onBack?: () => void
  leftControls?: ReactNode
  extraControls?: ReactNode
  titleAside?: ReactNode
  titleAction?: ReactNode
  singleLineControls?: boolean
}

export function PageHeader({
  title,
  subtitle,
  onBack,
  leftControls,
  extraControls,
  titleAside,
  titleAction,
  singleLineControls = false,
}: PageHeaderProps) {
  return (
    <header className="page-header">
      <div className="page-header-top">
        <div
          className={
            singleLineControls
              ? 'page-header-left page-header-line'
              : 'page-header-left'
          }
        >
          {onBack ? (
            <button type="button" className="btn btn-ghost" onClick={onBack}>
              <IconBack size={16} />
              Voltar
            </button>
          ) : null}
          {leftControls}
        </div>
        {extraControls ? (
          <div
            className={
              singleLineControls
                ? 'page-header-right page-header-line'
                : 'page-header-right'
            }
          >
            {extraControls}
          </div>
        ) : null}
      </div>
      <div className="page-header-copy">
        <div className="page-header-title-row">
          <div className="page-header-heading">
            <h1>{title}</h1>
            {titleAction}
          </div>
          {titleAside}
        </div>
        {subtitle ? <div className="page-header-subtitle">{subtitle}</div> : null}
      </div>
    </header>
  )
}

type PageShellProps = {
  children: ReactNode
  wide?: boolean
  compact?: boolean
}

export function PageShell({ children, wide = false, compact = false }: PageShellProps) {
  const className = [
    'page-shell',
    wide ? 'page-shell-wide' : '',
    compact ? 'page-shell-compact' : '',
  ]
    .filter(Boolean)
    .join(' ')
  return <main className={className}>{children}</main>
}
