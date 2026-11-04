import './StatusSwitch.css'

type StatusSwitchProps = {
  checked: boolean
  onChange: (checked: boolean) => void
  label?: string
}

export function StatusSwitch({
  checked,
  onChange,
  label = 'Ver inativos',
}: StatusSwitchProps) {
  return (
    <label className="status-switch">
      <span>{label}</span>
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className="status-switch-track" />
    </label>
  )
}
