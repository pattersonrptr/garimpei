import { useEffect, useState } from 'react'

import GroupIcon from '@mui/icons-material/Group'
import InventoryIcon from '@mui/icons-material/Inventory'
import NotificationsActiveIcon from '@mui/icons-material/NotificationsActive'
import WebIcon from '@mui/icons-material/Web'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Grid from '@mui/material/Grid'
import Link from '@mui/material/Link'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useTranslation } from 'react-i18next'
import { Link as RouterLink } from 'react-router-dom'
import { formatShortDateTime, today } from '@/lib/formatters'
import { logger } from '@/lib/logger'
import { storeStatus } from '@/lib/storeStatus'
import {
  getAdminSummary,
  type AdminSummary,
  type ScraperExecution,
} from '@/services/adminService'
import { getAllSourceWebsites } from '@/services/sourceWebsiteService'
import { getStoreRunState } from '@/services/storeRunStateService'

function StatCard({
  title,
  value,
  subtitle,
  icon,
}: {
  title: string
  value: number
  subtitle?: string
  icon: React.ReactNode
}) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Stack direction="row" alignItems="center" spacing={2}>
          <Box sx={{ color: 'primary.main' }}>{icon}</Box>
          <Box>
            <Typography variant="h4" fontWeight={700}>
              {value}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {title}
            </Typography>
            {subtitle && (
              <Typography variant="caption" color="text.disabled">
                {subtitle}
              </Typography>
            )}
          </Box>
        </Stack>
      </CardContent>
    </Card>
  )
}

function StatusChip({ status }: { status: string }) {
  const { t } = useTranslation('admin')
  const color =
    status === 'success'
      ? 'success'
      : status === 'failed'
        ? 'error'
        : status === 'running'
          ? 'info'
          : 'default'
  return <Chip label={t(`dashboard.executionStatus.${status}`, { defaultValue: status })} color={color} size="small" variant="outlined" />
}

function formatDate(iso: string | null) {
  if (!iso) return '—'
  return formatShortDateTime(iso)
}

/**
 * One line summing up the stores switched on ("3 ok, 1 with a problem"),
 * linking to the Stores screen (Phase 6, slice 6f-3; see lib/storeStatus).
 */
function StoresSummary() {
  const { t } = useTranslation('admin', { keyPrefix: 'dashboard.stores' })
  const [counts, setCounts] = useState<{ ok: number; problem: number } | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    getAllSourceWebsites()
      .then(async (stores) => {
        const states = await Promise.allSettled(
          stores.map((store) => getStoreRunState(store.name)),
        )
        const day = today()
        const statuses = stores.map((store, i) => {
          const result = states[i]
          return storeStatus(store, result.status === 'fulfilled' ? result.value : null, day)
        })
        if (!cancelled) {
          setCounts({
            ok: statuses.filter((s) => s === 'ok').length,
            problem: statuses.filter((s) => s === 'problem').length,
          })
        }
      })
      .catch((err: unknown) => {
        logger.error('Failed to load the stores summary', {}, err)
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <Paper sx={{ p: 3, mb: 4 }}>
      <Typography variant="h6" gutterBottom>
        {t('title')}
      </Typography>
      {failed && <Alert severity="error">{t('loadFailed')}</Alert>}
      {!failed && counts === null && <CircularProgress size={20} />}
      {counts && (
        <Link component={RouterLink} to="/admin/source-websites" variant="body1">
          {counts.problem > 0
            ? `${t('ok', { count: counts.ok })}, ${t('problem', { count: counts.problem })}`
            : t('ok', { count: counts.ok })}
        </Link>
      )}
    </Paper>
  )
}

export function AdminDashboardPage() {
  const { t } = useTranslation('admin')
  const [summary, setSummary] = useState<AdminSummary | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getAdminSummary()
      .then(setSummary)
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" mt={8}>
        <CircularProgress />
      </Box>
    )
  }

  if (!summary) {
    return (
      <Typography color="error" mt={4}>
        {t('dashboard.loadFailed')}
      </Typography>
    )
  }

  const { recentExecutions } = summary

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} gutterBottom>
        {t('dashboard.title')}
      </Typography>

      {/* ── Summary cards ──────────────────────────────────────────── */}
      <Grid container spacing={3} mb={4}>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard
            title={t('dashboard.cards.users')}
            value={summary.totalUsers}
            subtitle={t('dashboard.cards.active', { count: summary.activeUsers })}
            icon={<GroupIcon fontSize="large" />}
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard
            title={t('dashboard.cards.alerts')}
            value={summary.totalAlerts}
            subtitle={t('dashboard.cards.active', { count: summary.activeAlerts })}
            icon={<NotificationsActiveIcon fontSize="large" />}
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard
            title={t('dashboard.cards.products')}
            value={summary.totalProducts}
            icon={<InventoryIcon fontSize="large" />}
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard
            title={t('dashboard.cards.websites')}
            value={summary.totalSourceWebsites}
            subtitle={t('dashboard.cards.active', { count: summary.activeSourceWebsites })}
            icon={<WebIcon fontSize="large" />}
          />
        </Grid>
      </Grid>

      {/* ── Stores summary (6f-3) ───────────────────────────────── */}
      <StoresSummary />

      {/* ── Recent executions table ────────────────────────────────── */}
      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" gutterBottom>
          {t('dashboard.executions.title')}
        </Typography>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>ID</TableCell>
                <TableCell>{t('dashboard.executions.configId')}</TableCell>
                <TableCell>{t('dashboard.executions.status')}</TableCell>
                <TableCell align="right">{t('dashboard.executions.results')}</TableCell>
                <TableCell>{t('dashboard.executions.started')}</TableCell>
                <TableCell>{t('dashboard.executions.error')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {recentExecutions.map((exec: ScraperExecution) => (
                <TableRow key={exec.id}>
                  <TableCell>{exec.id}</TableCell>
                  <TableCell>{exec.searchConfigId}</TableCell>
                  <TableCell>
                    <StatusChip status={exec.status} />
                  </TableCell>
                  <TableCell align="right">
                    {exec.resultsCount ?? '—'}
                  </TableCell>
                  <TableCell>{formatDate(exec.startedAt)}</TableCell>
                  <TableCell>
                    {exec.errorMessage ? (
                      <Typography
                        variant="caption"
                        color="error"
                        sx={{ maxWidth: 200, display: 'block', overflow: 'hidden', textOverflow: 'ellipsis' }}
                      >
                        {exec.errorMessage}
                      </Typography>
                    ) : (
                      '—'
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      </Paper>
    </Box>
  )
}
