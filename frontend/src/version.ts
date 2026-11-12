export type VersionBump = 'major' | 'minor' | 'patch'

/** Formato canônico: vX.Y.ZZ (patch com dois dígitos). */
export function formatVersion(major: number, minor: number, patch: number) {
  return `v${major}.${minor}.${String(patch).padStart(2, '0')}`
}

export function bumpVersion(
  latest: string | null | undefined,
  kind: VersionBump,
) {
  const parts = (latest || 'v0.0.00')
    .replace(/^v/, '')
    .split('.')
    .map((part) => Number(part) || 0)
  const [x = 0, y = 0, z = 0] = parts
  if (kind === 'major') return formatVersion(x + 1, 0, 0)
  if (kind === 'minor') return formatVersion(x, y + 1, 0)
  return formatVersion(x, y, z + 1)
}
