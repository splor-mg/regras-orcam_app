export const NOTAS_MAX = 20000

export const HIGHLIGHTS = [
  { id: 'hl-amarelo', label: 'Amarelo', color: '#ffe08a' },
  { id: 'hl-verde', label: 'Verde', color: '#b7e4c7' },
  { id: 'hl-azul', label: 'Azul', color: '#b8d4f0' },
  { id: 'hl-rosa', label: 'Rosa', color: '#f5c2d0' },
  { id: 'hl-laranja', label: 'Laranja', color: '#f5d0a9' },
] as const

export type HighlightId = (typeof HIGHLIGHTS)[number]['id']

const HIGHLIGHT_IDS = new Set<string>(HIGHLIGHTS.map((item) => item.id))
const HEX_TO_CLASS = new Map(
  HIGHLIGHTS.map((item) => [item.color.toLowerCase(), item.id]),
)
const SKIP_TAGS = new Set([
  'SCRIPT',
  'STYLE',
  'IFRAME',
  'OBJECT',
  'NOSCRIPT',
])

function parseStyle(value: string): Record<string, string> {
  const saida: Record<string, string> = {}
  for (const parte of value.split(';')) {
    const corte = parte.indexOf(':')
    if (corte < 0) continue
    saida[parte.slice(0, corte).trim().toLowerCase()] = parte
      .slice(corte + 1)
      .trim()
      .toLowerCase()
  }
  return saida
}

function normalizeHex(value: string): string | null {
  const compact = value.replace(/\s+/g, '').toLowerCase()
  const hex = compact.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/)
  if (hex) {
    const bruto = hex[1]
    if (bruto.length === 3) {
      return `#${bruto[0]}${bruto[0]}${bruto[1]}${bruto[1]}${bruto[2]}${bruto[2]}`
    }
    return `#${bruto}`
  }
  const rgb = compact.match(/^rgb\((\d{1,3}),(\d{1,3}),(\d{1,3})\)$/)
  if (!rgb) return null
  const canais = [Number(rgb[1]), Number(rgb[2]), Number(rgb[3])]
  if (canais.some((canal) => canal > 255)) return null
  return `#${canais.map((canal) => canal.toString(16).padStart(2, '0')).join('')}`
}

function highlightClass(element: HTMLElement): HighlightId | '' {
  for (const classe of element.classList) {
    if (HIGHLIGHT_IDS.has(classe)) return classe as HighlightId
  }
  const estilo = parseStyle(element.getAttribute('style') || '')
  const fundo = estilo['background-color'] || estilo.background || ''
  const hex = normalizeHex(fundo)
  if (!hex) return ''
  return (HEX_TO_CLASS.get(hex) as HighlightId | undefined) ?? ''
}

function isBold(element: HTMLElement, estilo: Record<string, string>): boolean {
  if (element.tagName === 'B' || element.tagName === 'STRONG') return true
  return ['bold', 'bolder', '700', '800', '900'].includes(
    estilo['font-weight'] || '',
  )
}

function isItalic(
  element: HTMLElement,
  estilo: Record<string, string>,
): boolean {
  if (element.tagName === 'I' || element.tagName === 'EM') return true
  return estilo['font-style'] === 'italic'
}

function isUnderline(
  element: HTMLElement,
  estilo: Record<string, string>,
): boolean {
  if (element.tagName === 'U') return true
  const deco = `${estilo['text-decoration'] || ''} ${estilo['text-decoration-line'] || ''}`
  return deco.includes('underline')
}

function wrap(
  doc: Document,
  tag: string,
  child: Node,
  className?: string,
): HTMLElement {
  const node = doc.createElement(tag)
  if (className) node.className = className
  node.appendChild(child)
  return node
}

function sanitizeNode(doc: Document, node: Node): Node | null {
  if (node.nodeType === Node.TEXT_NODE) {
    return doc.createTextNode(node.textContent || '')
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return null
  const element = node as HTMLElement
  if (SKIP_TAGS.has(element.tagName)) return null
  if (element.tagName === 'BR') return doc.createElement('br')

  const fragment = doc.createDocumentFragment()
  for (const child of Array.from(element.childNodes)) {
    const limpo = sanitizeNode(doc, child)
    if (limpo) fragment.appendChild(limpo)
  }

  const estilo = parseStyle(element.getAttribute('style') || '')
  let atual: Node = fragment
  const destaque = highlightClass(element)
  if (
    destaque &&
    (element.tagName === 'MARK' ||
      element.tagName === 'SPAN' ||
      element.tagName === 'FONT')
  ) {
    atual = wrap(doc, 'mark', atual, destaque)
  } else if (element.tagName === 'MARK') {
    atual = wrap(doc, 'mark', atual, 'hl-amarelo')
  }
  if (isUnderline(element, estilo)) atual = wrap(doc, 'u', atual)
  if (isItalic(element, estilo)) atual = wrap(doc, 'em', atual)
  if (isBold(element, estilo)) atual = wrap(doc, 'strong', atual)
  if (element.tagName === 'P' || element.tagName === 'DIV') {
    atual = wrap(doc, 'p', atual)
  }
  return atual
}

export function textoVisivelNotas(html: string): string {
  const doc = new DOMParser().parseFromString(html, 'text/html')
  return (doc.body.textContent || '').replace(/\u00a0/g, ' ').trim()
}

export function sanitizarNotas(bruto: string): string {
  const texto = bruto || ''
  if (!texto.trim()) return ''
  const origem = new DOMParser().parseFromString(texto, 'text/html')
  const destino = origem.implementation.createHTMLDocument('')
  for (const child of Array.from(origem.body.childNodes)) {
    const limpo = sanitizeNode(destino, child)
    if (limpo) destino.body.appendChild(limpo)
  }
  let html = destino.body.innerHTML.trim()
  html = html.replace(/(?:<p>\s*<\/p>)+/g, '')
  html = html.replace(/(?:<br\s*\/?>)+$/gi, '').trim()
  if (!textoVisivelNotas(html)) return ''
  return html
}
