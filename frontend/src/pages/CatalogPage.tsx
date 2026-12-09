/**
 * Catalog page ("Catálogo", 6f-1b): the books in the catalog, a page at a
 * time, with what the stores offer. A row opens the book's offers. Read
 * only; no search yet.
 */

import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Link from '@mui/material/Link'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { DataGrid, type GridColDef, type GridPaginationModel } from '@mui/x-data-grid'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/components/common/PageHeader'
import { usePaginatedResource } from '@/hooks/usePaginatedResource'
import { formatCurrency, formatDateTime } from '@/lib/formatters'
import { logger } from '@/lib/logger'
import { getBook, getCatalogBooks } from '@/services/bookService'
import type { BookWithOffers, CatalogBook } from '@/types/book'

const NONE = '—'

function priceOrNone(price: number | null): string {
  return price === null ? NONE : formatCurrency(price)
}

function dateOrNone(timestamp: string | null): string {
  return timestamp === null ? NONE : formatDateTime(timestamp)
}

// ---------------------------------------------------------------------------
// Offers dialog
// ---------------------------------------------------------------------------

type OffersState =
  | { status: 'loading' }
  | { status: 'loaded'; book: BookWithOffers }
  | { status: 'failed' }

function OffersDialog({ book, onClose }: { book: CatalogBook; onClose: () => void }) {
  const { t } = useTranslation(['admin', 'products'])
  const [state, setState] = useState<OffersState>({ status: 'loading' })

  useEffect(() => {
    let cancelled = false
    getBook(book.isbn13)
      .then((loaded) => {
        if (!cancelled) setState({ status: 'loaded', book: loaded })
      })
      .catch((err: unknown) => {
        logger.error('Failed to load the offers', { isbn: book.isbn13 }, err)
        if (!cancelled) setState({ status: 'failed' })
      })
    return () => {
      cancelled = true
    }
  }, [book.isbn13])

  return (
    <Dialog open onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{t('catalog.offers.title', { title: book.title })}</DialogTitle>
      <DialogContent>
        {state.status === 'loading' && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
            <CircularProgress />
          </Box>
        )}
        {state.status === 'failed' && (
          <Alert severity="error">{t('catalog.offers.loadFailed')}</Alert>
        )}
        {state.status === 'loaded' && state.book.offers.length === 0 && (
          <Typography color="text.secondary">{t('catalog.offers.none')}</Typography>
        )}
        {state.status === 'loaded' && state.book.offers.length > 0 && (
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>{t('catalog.offers.store')}</TableCell>
                  <TableCell>{t('catalog.offers.condition')}</TableCell>
                  <TableCell align="right">{t('catalog.offers.price')}</TableCell>
                  <TableCell>{t('catalog.offers.stock')}</TableCell>
                  <TableCell>{t('catalog.offers.checkedAt')}</TableCell>
                  <TableCell />
                </TableRow>
              </TableHead>
              <TableBody>
                {state.book.offers.map((offer) => (
                  <TableRow key={offer.url}>
                    <TableCell>{offer.store}</TableCell>
                    <TableCell>{t(`products:condition.${offer.condition}`)}</TableCell>
                    <TableCell align="right">{formatCurrency(offer.price)}</TableCell>
                    <TableCell>
                      {offer.isAvailable
                        ? t('catalog.offers.inStock')
                        : t('catalog.offers.outOfStock')}
                    </TableCell>
                    <TableCell>{dateOrNone(offer.lastCheckedAt)}</TableCell>
                    <TableCell>
                      <Link href={offer.url} target="_blank" rel="noopener noreferrer">
                        {t('catalog.offers.open')}
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('catalog.offers.close')}</Button>
      </DialogActions>
    </Dialog>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function CatalogPage() {
  const { t } = useTranslation(['admin', 'common'])
  const [paginationModel, setPaginationModel] = useState<GridPaginationModel>({
    page: 0,
    pageSize: 10,
  })
  const [openBook, setOpenBook] = useState<CatalogBook | null>(null)

  const fetcher = useCallback(
    () =>
      getCatalogBooks({
        limit: paginationModel.pageSize,
        offset: paginationModel.page * paginationModel.pageSize,
      }),
    [paginationModel],
  )

  const { items, total, loading, error } = usePaginatedResource(fetcher)

  const columns: GridColDef<CatalogBook>[] = [
    {
      field: 'coverUrl',
      headerName: t('catalog.columns.cover'),
      width: 80,
      sortable: false,
      valueFormatter: (value: string | null) =>
        value ? t('common:yesNo.yes') : t('common:yesNo.no'),
    },
    {
      field: 'title',
      headerName: t('catalog.columns.title'),
      flex: 1,
      minWidth: 220,
      sortable: false,
      renderCell: ({ row }) => (
        <Box sx={{ lineHeight: 1.3, py: 1 }}>
          <Typography variant="body2">{row.title}</Typography>
          <Typography variant="caption" color="text.secondary">
            {row.authors.join(', ')}
          </Typography>
        </Box>
      ),
    },
    { field: 'isbn13', headerName: t('catalog.columns.isbn'), width: 150, sortable: false },
    {
      field: 'offerCount',
      headerName: t('catalog.columns.offers'),
      width: 90,
      type: 'number',
      sortable: false,
    },
    {
      field: 'lowestNew',
      headerName: t('catalog.columns.lowestNew'),
      width: 120,
      sortable: false,
      valueFormatter: (value: number | null) => priceOrNone(value),
    },
    {
      field: 'lowestUsed',
      headerName: t('catalog.columns.lowestUsed'),
      width: 120,
      sortable: false,
      valueFormatter: (value: number | null) => priceOrNone(value),
    },
    {
      field: 'lastCheckedAt',
      headerName: t('catalog.columns.lastCheck'),
      width: 180,
      sortable: false,
      valueFormatter: (value: string | null) => dateOrNone(value),
    },
  ]

  return (
    <Box>
      <PageHeader title={t('catalog.title')} subtitle={t('catalog.subtitle')} />

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {t('catalog.loadFailed')}
        </Alert>
      )}

      <DataGrid
        rows={items}
        columns={columns}
        getRowId={(book) => book.isbn13}
        rowCount={total}
        loading={loading}
        paginationMode="server"
        paginationModel={paginationModel}
        onPaginationModelChange={setPaginationModel}
        pageSizeOptions={[10, 25, 50]}
        getRowHeight={() => 'auto'}
        onRowClick={({ row }) => setOpenBook(row)}
        disableRowSelectionOnClick
        disableColumnMenu
        autoHeight
        sx={{
          '& .MuiDataGrid-row': { cursor: 'pointer' },
          // Auto-height rows: keep every cell in line with the two-line title.
          '& .MuiDataGrid-cell': { display: 'flex', alignItems: 'center' },
        }}
      />

      {openBook && <OffersDialog book={openBook} onClose={() => setOpenBook(null)} />}
    </Box>
  )
}
