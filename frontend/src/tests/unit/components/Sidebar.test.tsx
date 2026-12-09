/**
 * Tests for components/layout/Sidebar.tsx: the admin menu names the listings
 * screen "Anúncios" / "Listings" (#312); the Catalog is its first item, while
 * the Dashboard stays the home page (6f-1b, decision 17).
 */

import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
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

/** Shows where the menu took the admin. */
function CurrentPath() {
  return <p data-testid="path">{useLocation().pathname}</p>
}

describe('Sidebar — Catalog first', () => {
  it('lists the Catalog as the first item, in English', () => {
    renderMenu()

    expect(screen.getAllByRole('button')[0]).toHaveAccessibleName('Catalog')
  })

  it('lists the Catalog as the first item, in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderMenu()

    expect(screen.getAllByRole('button')[0]).toHaveAccessibleName('Catálogo')
  })

  it('keeps the Admin Dashboard in the menu', () => {
    renderMenu()

    expect(screen.getByRole('button', { name: 'Admin Dashboard' })).toBeInTheDocument()
  })

  it('opens the Catalog screen', async () => {
    render(
      <MemoryRouter initialEntries={['/admin']}>
        <Sidebar open />
        <Routes>
          <Route path="*" element={<CurrentPath />} />
        </Routes>
      </MemoryRouter>,
    )

    await userEvent.click(screen.getByRole('button', { name: 'Catalog' }))

    expect(screen.getByTestId('path')).toHaveTextContent('/admin/catalog')
  })
})

describe('Sidebar — stores screen', () => {
  it('names the stores screen "Stores" in English', () => {
    renderMenu()

    expect(screen.getByRole('button', { name: 'Stores' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Source Websites' })).not.toBeInTheDocument()
  })

  it('names the stores screen "Lojas" in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderMenu()

    expect(screen.getByRole('button', { name: 'Lojas' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sites' })).not.toBeInTheDocument()
  })
})
