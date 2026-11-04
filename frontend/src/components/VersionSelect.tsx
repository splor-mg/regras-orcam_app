import { useEffect, useRef, useState } from 'react'
import { CURRENT_VERSION } from '../paths'
import { IconChevron } from './icons'
import './VersionSelect.css'

type VersionSelectProps = {
  versions: string[]
  value: string
  onChange: (version: string) => void
  loading?: boolean
}

function labelOf(version: string) {
  return version === CURRENT_VERSION ? 'Versão atual' : version
}

export function VersionSelect({
  versions,
  value,
  onChange,
  loading = false,
}: VersionSelectProps) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const options =
    versions.length > 0 ? [CURRENT_VERSION, ...versions] : [CURRENT_VERSION]

  useEffect(() => {
    const onPointer = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    window.addEventListener('mousedown', onPointer)
    return () => window.removeEventListener('mousedown', onPointer)
  }, [])

  if (!loading && versions.length === 0) {
    return null
  }

  return (
    <div className="version-select" ref={rootRef}>
      <button
        type="button"
        className="btn btn-secondary"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-busy={loading}
        onClick={() => setOpen((current) => !current)}
      >
        {labelOf(value)}
        {loading ? (
          <span className="version-select-spinner" aria-label="Carregando versões" />
        ) : (
          <IconChevron size={16} />
        )}
      </button>
      {open ? (
        <div className="version-select-menu" role="listbox">
          {options.map((version) => (
            <button
              key={version}
              type="button"
              role="option"
              aria-selected={version === value}
              className={
                version === value
                  ? 'version-select-option version-select-option-current'
                  : 'version-select-option'
              }
              onClick={() => {
                onChange(version)
                setOpen(false)
              }}
            >
              {labelOf(version)}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}
