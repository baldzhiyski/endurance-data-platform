import { createTheme } from '@mui/material/styles';

export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: '#c5ee78', contrastText: '#111718' },
    background: { default: '#111718', paper: '#192223' },
  },
  typography: { fontFamily: 'system-ui, sans-serif' },
  shape: { borderRadius: 10 },
});
