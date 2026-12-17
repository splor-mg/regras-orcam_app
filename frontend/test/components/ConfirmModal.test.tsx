import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ConfirmModal } from '../../src/components/ConfirmModal'

describe('ConfirmModal', () => {
  it('exige o motivo e envia o texto sem espaços nas pontas', async () => {
    const user = userEvent.setup()
    const onConfirm = vi.fn()
    render(
      <ConfirmModal
        title="Excluir regra"
        message="Descreva o motivo"
        promptLabel="Motivo"
        promptRequired
        onConfirm={onConfirm}
        onCancel={vi.fn()}
      />,
    )
    const confirmar = screen.getByRole('button', { name: 'Confirmar' })
    expect(confirmar).toBeDisabled()
    await user.type(screen.getByRole('textbox', { name: 'Motivo' }), '  deixou de valer  ')
    await user.click(confirmar)
    expect(onConfirm).toHaveBeenCalledWith({
      value: 'deixou de valer',
      checked: false,
      choice: '',
    })
  })

  it('fecha com Escape e destaca a ação bloqueada', async () => {
    const user = userEvent.setup()
    const onCancel = vi.fn()
    render(
      <ConfirmModal
        title="Salvar regra"
        message="Confirme a gravação"
        error="AÇÃO NÃO PERMITIDA: o pacote está inativo."
        onConfirm={vi.fn()}
        onCancel={onCancel}
      />,
    )
    expect(screen.getByText('AÇÃO NÃO PERMITIDA:')).toBeInTheDocument()
    expect(screen.getByText(/o pacote está inativo/)).toBeInTheDocument()
    await user.keyboard('{Escape}')
    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('não fecha enquanto a gravação está em andamento', async () => {
    const user = userEvent.setup()
    const onCancel = vi.fn()
    render(
      <ConfirmModal
        title="Salvar regra"
        message="Confirme a gravação"
        busy
        onConfirm={vi.fn()}
        onCancel={onCancel}
      />,
    )
    expect(screen.getByText('Gravando no repositório…')).toBeInTheDocument()
    await user.keyboard('{Escape}')
    expect(onCancel).not.toHaveBeenCalled()
  })
})
