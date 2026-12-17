import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { StatusSwitch } from '../../src/components/StatusSwitch'

describe('StatusSwitch', () => {
  it('informa a nova posição do interruptor', async () => {
    const user = userEvent.setup()
    const onChange = vi.fn()
    render(<StatusSwitch checked={false} onChange={onChange} />)
    await user.click(screen.getByRole('checkbox', { name: 'Ver inativos' }))
    expect(onChange).toHaveBeenCalledWith(true)
  })
})
