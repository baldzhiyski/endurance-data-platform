import { createTheme } from '@mui/material/styles';

// Dark theme. The lime primary is the brand accent for controls and headings;
// chart series use the validated palette in features/report/sports.ts instead.
export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: '#c5ee78', contrastText: '#111718' },
    background: { default: '#111718', paper: '#192223' },
    text: { primary: '#eef2f1', secondary: '#9fabab' },
    divider: '#2c3839',
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
    button: { textTransform: 'none', fontWeight: 600 },
  },
  shape: { borderRadius: 10 },
});
