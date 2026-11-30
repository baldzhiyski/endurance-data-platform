import { createTheme } from '@mui/material/styles';

// Dark theme. The lime primary is the brand accent for controls and headings;
// chart series use the validated palette in features/report/sports.ts instead.
export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: '#c5ee78', contrastText: '#111718' },
    background: { default: '#090d0d', paper: '#141a19' },
    text: { primary: '#eef2f1', secondary: '#95a3a2' },
    divider: '#253030',
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
    button: { textTransform: 'none', fontWeight: 600 },
  },
  shape: { borderRadius: 10 },
});
