/**
 * App root — sets up providers and the router.
 */

import CssBaseline from '@mui/material/CssBaseline'
import { createTheme, ThemeProvider } from '@mui/material/styles'
import { SnackbarProvider } from 'notistack'
import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { BrowserRouter } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import { muiLocaleFor } from '@/i18n/mui'
import { AppRouter } from '@/router'

// The public site's look (web/src/app/globals.css): gold bar, ink on paper.
const GOLD = '#ffc928'
const INK = '#1a1712'
const DISPLAY_FONT = '"Bricolage Grotesque", "DM Sans", system-ui, sans-serif'

const themeOptions = {
  palette: {
    // Text-safe gold for links, buttons and the active menu item
    primary: { main: '#7a5a00', contrastText: '#ffffff' },
    secondary: { main: GOLD, contrastText: INK },
    success: { main: '#1f7a3d' },
    error: { main: '#c2452f' },
    background: { default: '#fffdf6', paper: '#ffffff' },
    text: { primary: INK, secondary: '#6a6355' },
    divider: '#ece5d2',
  },
  shape: { borderRadius: 12 },
  typography: {
    fontFamily: '"DM Sans", system-ui, "Helvetica", "Arial", sans-serif',
    h1: { fontFamily: DISPLAY_FONT, fontWeight: 800 },
    h2: { fontFamily: DISPLAY_FONT, fontWeight: 800 },
    h3: { fontFamily: DISPLAY_FONT, fontWeight: 800 },
    h4: { fontFamily: DISPLAY_FONT, fontWeight: 800 },
    h5: { fontFamily: DISPLAY_FONT, fontWeight: 700 },
    h6: { fontFamily: DISPLAY_FONT, fontWeight: 700 },
    button: { fontWeight: 700 },
  },
  components: {
    MuiAppBar: {
      styleOverrides: { root: { backgroundColor: GOLD, color: INK } },
    },
    MuiPaper: {
      styleOverrides: { outlined: { borderColor: '#ece5d2' } },
    },
  },
}

export default function App() {
  const { i18n } = useTranslation()
  const language = i18n.resolvedLanguage ?? i18n.language
  // MUI's own texts (pagination, DataGrid…) follow the active language
  const theme = useMemo(
    () => createTheme(themeOptions, ...muiLocaleFor(language)),
    [language],
  )

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <SnackbarProvider
        maxSnack={3}
        anchorOrigin={{ vertical: 'top', horizontal: 'center' }}
        autoHideDuration={4000}
      >
        <BrowserRouter>
          <AuthProvider>
            <AppRouter />
          </AuthProvider>
        </BrowserRouter>
      </SnackbarProvider>
    </ThemeProvider>
  )
}
