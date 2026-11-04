import { useRef, type PointerEvent } from 'react'
import { hexToRgb, hsvToRgb, normalizeHex, rgbToHex, rgbToHsv } from '../color'
import './RgbMap.css'

type RgbMapProps = {
  value: string
  onChange: (hex: string) => void
}

export function RgbMap({ value, onChange }: RgbMapProps) {
  const hex = normalizeHex(value) ?? '#F54927'
  const rgb = hexToRgb(hex)
  const hsv = rgbToHsv(rgb.r, rgb.g, rgb.b)
  const squareRef = useRef<HTMLDivElement>(null)

  function emitHsv(h: number, s: number, v: number) {
    const next = hsvToRgb(h, s, v)
    onChange(rgbToHex(next.r, next.g, next.b))
  }

  function pickSquare(event: PointerEvent<HTMLDivElement>) {
    const bounds = squareRef.current?.getBoundingClientRect()
    if (!bounds) return
    const s = Math.min(1, Math.max(0, (event.clientX - bounds.left) / bounds.width))
    const v = 1 - Math.min(1, Math.max(0, (event.clientY - bounds.top) / bounds.height))
    emitHsv(hsv.h, s, v)
  }

  function setChannel(channel: 'r' | 'g' | 'b', raw: string) {
    const next = Math.min(255, Math.max(0, Number(raw) || 0))
    onChange(
      rgbToHex(
        channel === 'r' ? next : rgb.r,
        channel === 'g' ? next : rgb.g,
        channel === 'b' ? next : rgb.b,
      ),
    )
  }

  return (
    <div className="rgb-map">
      <div className="rgb-map-preview">
        <span style={{ background: hex }} />
        <input
          aria-label="Cor hexadecimal"
          value={hex}
          spellCheck={false}
          onChange={(event) => {
            const next = normalizeHex(event.target.value)
            if (next) onChange(next)
            else onChange(event.target.value)
          }}
        />
      </div>
      <div
        ref={squareRef}
        className="rgb-map-square"
        role="slider"
        aria-label="Mapa de saturação e brilho"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(hsv.s * 100)}
        style={{
          background: `linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, hsl(${hsv.h} 100% 50%))`,
        }}
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId)
          pickSquare(event)
        }}
        onPointerMove={(event) => {
          if (event.buttons !== 1) return
          pickSquare(event)
        }}
      >
        <span
          className="rgb-map-cursor"
          style={{
            left: `${hsv.s * 100}%`,
            top: `${(1 - hsv.v) * 100}%`,
          }}
        />
      </div>
      <input
        className="rgb-map-hue"
        type="range"
        min={0}
        max={360}
        aria-label="Matiz"
        value={Math.round(hsv.h)}
        onChange={(event) => emitHsv(Number(event.target.value), hsv.s, hsv.v)}
      />
      <div className="rgb-map-channels">
        {(['r', 'g', 'b'] as const).map((channel) => (
          <label key={channel}>
            {channel.toUpperCase()}
            <input
              type="number"
              min={0}
              max={255}
              value={rgb[channel]}
              onChange={(event) => setChannel(channel, event.target.value)}
            />
          </label>
        ))}
      </div>
    </div>
  )
}
