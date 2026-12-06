/**
 * Tests for pages/UsersPage.tsx: what the admin is told when the API
 * refuses to delete a user (#239).
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SnackbarProvider } from 'notistack'
import i18n from '@/i18n'
import { UsersPage } from '@/pages/UsersPage'
import { deleteUser, getUsers, updateUser } from '@/services/userService'
import type { User } from '@/types/user'

vi.mock('@/services/userService', () => ({
  getUsers: vi.fn(),
  deleteUser: vi.fn(),
  updateUser: vi.fn(),
}))

const auth = vi.hoisted(() => ({ isSuperuser: true }))

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => auth,
}))

function user(id: string, username: string, changes: Partial<User> = {}): User {
  return {
    id,
    username,
    email: `${username}@example.com`,
    isActive: true,
    isStaff: false,
    isSuperuser: false,
    createdAt: '2026-11-01T10:00:00',
    plan: 'Free',
    alertCount: 0,
    ...changes,
  }
}

const USERS = [user('1', 'ana'), user('2', 'bia'), user('3', 'caio')]

/** An axios-style error carrying one JSON:API error. */
function apiError(status: number, code: string, detail: string) {
  return {
    response: {
      status,
      data: { errors: [{ status: String(status), code, detail }] },
    },
  }
}

const SERVER_DETAIL = 'Server text that must not reach the admin'

function renderPage() {
  return render(
    <SnackbarProvider>
      <UsersPage />
    </SnackbarProvider>,
  )
}

async function deleteOne(username: string) {
  const row = (await screen.findByText(username)).closest('[role="row"]') as HTMLElement
  await userEvent.click(within(row).getByRole('button', { name: 'Delete' }))
  const dialog = await screen.findByRole('dialog')
  await userEvent.click(within(dialog).getByRole('button', { name: /delete|excluir/i }))
}

beforeEach(() => {
  vi.mocked(getUsers).mockResolvedValue({ items: USERS, total: USERS.length })
})

afterEach(async () => {
  vi.clearAllMocks()
  auth.isSuperuser = true
  await i18n.changeLanguage('en')
})

async function rowOf(username: string): Promise<HTMLElement> {
  return (await screen.findByText(username)).closest('[role="row"]') as HTMLElement
}

describe('UsersPage — plan and alerts', () => {
  it('shows each user’s plan and number of alerts', async () => {
    vi.mocked(getUsers).mockResolvedValue({
      items: [
        user('1', 'ana', { plan: 'Pro', alertCount: 7 }),
        user('2', 'bia', { plan: 'Free', alertCount: 0 }),
      ],
      total: 2,
    })
    renderPage()

    const ana = await rowOf('ana')
    const bia = await rowOf('bia')

    expect(screen.getByRole('columnheader', { name: 'Plan' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Alerts' })).toBeInTheDocument()
    expect(within(ana).getByText('Pro')).toBeInTheDocument()
    expect(within(ana).getByText('7')).toBeInTheDocument()
    expect(within(bia).getByText('Free')).toBeInTheDocument()
    expect(within(bia).getByText('0')).toBeInTheDocument()
  })
})

describe('UsersPage — promote to admin', () => {
  async function promote(username: string) {
    const row = await rowOf(username)
    await userEvent.click(within(row).getByRole('button', { name: 'Promote to admin' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/ana/)).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Promote' }))
  }

  it('makes the account admin after confirming, and the row shows it', async () => {
    vi.mocked(getUsers)
      .mockResolvedValueOnce({ items: [user('1', 'ana')], total: 1 })
      .mockResolvedValue({ items: [user('1', 'ana', { isSuperuser: true })], total: 1 })
    vi.mocked(updateUser).mockResolvedValue(user('1', 'ana', { isSuperuser: true }))
    renderPage()

    await promote('ana')

    expect(updateUser).toHaveBeenCalledWith('1', { isSuperuser: true })
    expect(await screen.findByText('ana is now an admin')).toBeInTheDocument()
    await waitFor(() => expect(getUsers).toHaveBeenCalledTimes(2))
    const row = await rowOf('ana')
    await waitFor(() =>
      expect(
        within(row).queryByRole('button', { name: 'Promote to admin' }),
      ).not.toBeInTheDocument(),
    )
  })

  it('does not promote when the admin cancels', async () => {
    vi.mocked(getUsers).mockResolvedValue({ items: [user('1', 'ana')], total: 1 })
    renderPage()

    const row = await rowOf('ana')
    await userEvent.click(within(row).getByRole('button', { name: 'Promote to admin' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: /cancel/i }))

    expect(updateUser).not.toHaveBeenCalled()
  })

  it('says so when the promotion fails', async () => {
    vi.mocked(getUsers).mockResolvedValue({ items: [user('1', 'ana')], total: 1 })
    vi.mocked(updateUser).mockRejectedValue(apiError(500, 'INTERNAL_ERROR', SERVER_DETAIL))
    renderPage()

    await promote('ana')

    expect(await screen.findByText('Failed to promote user')).toBeInTheDocument()
    expect(screen.queryByText(SERVER_DETAIL)).not.toBeInTheDocument()
  })

  it('offers no promotion for an account that is already admin', async () => {
    vi.mocked(getUsers).mockResolvedValue({
      items: [user('1', 'ana', { isSuperuser: true })],
      total: 1,
    })
    renderPage()

    const row = await rowOf('ana')

    expect(within(row).getByRole('button', { name: 'Edit' })).toBeInTheDocument()
    expect(
      within(row).queryByRole('button', { name: 'Promote to admin' }),
    ).not.toBeInTheDocument()
  })

  it('offers no promotion to a staff member who is not superuser', async () => {
    auth.isSuperuser = false
    vi.mocked(getUsers).mockResolvedValue({ items: [user('1', 'ana')], total: 1 })
    renderPage()

    await screen.findByText('ana')

    expect(screen.queryByRole('button', { name: 'Promote to admin' })).not.toBeInTheDocument()
  })
})

describe('UsersPage — single delete refused', () => {
  it('explains that the user has data and suggests deactivating, from the error code', async () => {
    vi.mocked(deleteUser).mockRejectedValue(apiError(409, 'USER_HAS_DATA', SERVER_DETAIL))
    renderPage()

    await deleteOne('ana')

    expect(
      await screen.findByText(
        'Cannot delete: this user still has data. Deactivate the user instead.',
      ),
    ).toBeInTheDocument()
    expect(screen.queryByText(SERVER_DETAIL)).not.toBeInTheDocument()
    expect(screen.queryByText('Failed to delete user')).not.toBeInTheDocument()
  })

  it('explains it in Portuguese when the admin uses pt-BR', async () => {
    await i18n.changeLanguage('pt-BR')
    vi.mocked(deleteUser).mockRejectedValue(apiError(409, 'USER_HAS_DATA', SERVER_DETAIL))
    renderPage()

    const row = (await screen.findByText('ana')).closest('[role="row"]') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: 'Excluir' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Excluir' }))

    expect(
      await screen.findByText(
        'Não é possível excluir: este usuário ainda tem dados. Desative o usuário.',
      ),
    ).toBeInTheDocument()
  })

  it('keeps the generic message for any other failure', async () => {
    vi.mocked(deleteUser).mockRejectedValue(apiError(500, 'INTERNAL_ERROR', SERVER_DETAIL))
    renderPage()

    await deleteOne('ana')

    expect(await screen.findByText('Failed to delete user')).toBeInTheDocument()
  })
})

describe('UsersPage — bulk delete with mixed results', () => {
  it('tells how many users were deleted and how many were kept, then refreshes the list', async () => {
    vi.mocked(deleteUser).mockImplementation(async (id: string) => {
      if (id === '1') return undefined
      if (id === '2') throw apiError(409, 'USER_HAS_DATA', SERVER_DETAIL)
      throw apiError(404, 'NOT_FOUND', SERVER_DETAIL)
    })
    renderPage()
    await screen.findByText('ana')

    await userEvent.click(screen.getByRole('checkbox', { name: /select all rows/i }))
    await userEvent.click(screen.getByRole('button', { name: /delete selected/i }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Delete' }))

    expect(await screen.findByText('Deleted: 1. Not deleted: 2.')).toBeInTheDocument()
    expect(deleteUser).toHaveBeenCalledTimes(3)
    await waitFor(() => expect(getUsers).toHaveBeenCalledTimes(2))
  })
})
