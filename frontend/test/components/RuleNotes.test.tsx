import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { RuleNotes } from '../../src/components/RuleNotes'

describe('RuleNotes', () => {
  it('mostra anotações formatadas no modo de visualização', () => {
    render(
      <RuleNotes
        value='<p>Art. 198: <strong>mínimo</strong> de <mark class="hl-amarelo">ASPS</mark>.</p>'
        readOnly
      />,
    )
    expect(screen.getByRole('heading', { name: 'Anotações' })).toBeInTheDocument()
    expect(
      screen.queryByText(
        'Contexto legal, explicações e observações sobre a regra.',
      ),
    ).not.toBeInTheDocument()
    expect(screen.getByText('mínimo').tagName).toBe('STRONG')
    expect(screen.getByText('ASPS').tagName).toBe('MARK')
  })

  it('mostra o editor com formatação no modo de edição', () => {
    render(<RuleNotes value="" readOnly={false} onChange={() => {}} />)
    expect(screen.getByRole('toolbar', { name: 'Formatação' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Negrito' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Itálico' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sublinhado' })).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Destacar em amarelo' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Anotações' })).toBeInTheDocument()
  })

  it('omite o container na visualização quando não há anotações', () => {
    const { container } = render(<RuleNotes value="" readOnly />)
    expect(container).toBeEmptyDOMElement()
  })
})
