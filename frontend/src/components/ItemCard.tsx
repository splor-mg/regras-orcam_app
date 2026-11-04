import { Children, type CSSProperties, type ReactNode } from 'react'
import type { ItemAction, ItemStatus } from '../types'
import './ItemCard.css'

type ItemCardProps = {
  title: string
  description?: string
  status: ItemStatus
  actions?: ItemAction[]
  variant?: 'tile' | 'row'
  kind?: 'default' | 'folder'
  badge?: ReactNode
  surface?: string
  onClick?: () => void
}

export function ItemCard({
  title,
  description,
  status,
  actions = [],
  variant = 'tile',
  kind = 'default',
  badge,
  surface,
  onClick,
}: ItemCardProps) {
  const visibleActions = actions.filter((action) => action.show)
  const className = [
    'item-card',
    variant === 'tile' ? 'item-card-tile' : 'item-card-row',
    status === 'inactive' ? 'item-card-inactive' : '',
    kind === 'folder' ? 'item-card-folder' : '',
  ]
    .filter(Boolean)
    .join(' ')

  const style: CSSProperties | undefined = surface
    ? { background: surface }
    : undefined

  return (
    <article className={className} style={style}>
      <button type="button" className="item-card-body" onClick={onClick}>
        {status === 'inactive' ? (
          <span className="item-card-status">Inativo</span>
        ) : null}
        <h2 className="item-card-title">
          {badge}
          <span>{title}</span>
        </h2>
        {description?.trim() ? (
          <p className="item-card-description">{description}</p>
        ) : null}
      </button>
      {visibleActions.length > 0 ? (
        <div className="item-card-actions">
          {visibleActions.map((action) => (
            <button
              key={action.label}
              type="button"
              className={
                action.tone === 'danger'
                  ? 'item-card-action item-card-action-danger'
                  : 'item-card-action'
              }
              title={action.label}
              aria-label={action.label}
              onClick={(event) => {
                event.stopPropagation()
                action.onClick()
              }}
            >
              {action.icon}
            </button>
          ))}
        </div>
      ) : null}
    </article>
  )
}

type ItemCollectionProps = {
  variant?: 'tile' | 'row'
  emptyMessage?: string
  children: ReactNode
}

export function ItemCollection({
  variant = 'tile',
  emptyMessage = 'Nenhum item encontrado.',
  children,
}: ItemCollectionProps) {
  const count = Children.count(children)
  if (count === 0) {
    return <p className="list-empty">{emptyMessage}</p>
  }

  return (
    <ul className={variant === 'tile' ? 'card-grid' : 'card-list'}>
      {Children.map(children, (child) => (
        <li>{child}</li>
      ))}
    </ul>
  )
}
