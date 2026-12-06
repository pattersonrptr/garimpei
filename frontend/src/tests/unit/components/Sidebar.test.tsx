/**
 * Tests for components/layout/Sidebar.tsx: the admin menu names the listings
 * screen "Anúncios" / "Listings" (#312).
 */

import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import i18n from '@/i18n'
import { Sidebar } from '@/components/layout/Sidebar'

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ isStaff: true, isSuperuser: false }),
}))

function renderMenu() {
  return render(
    <MemoryRouter>
      <Sidebar open />
    </MemoryRouter>,
  )
}

afterEach(async () => {
  await i18n.changeLanguage('en')
})

describe('Sidebar — listings screen', () => {
  it('names the listings screen "Listings" in English', () => {
    renderMenu()

    expect(screen.getByRole('button', { name: 'Listings' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Products' })).not.toBeInTheDocument()
  })

  it('names the listings screen "Anúncios" in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderMenu()

    expect(screen.getByRole('button', { name: 'Anúncios' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Produtos' })).not.toBeInTheDocument()
  })
})
