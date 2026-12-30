import { createTheme } from '@mui/material/styles';

const neon = '#00e6a8';

export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: neon, light: '#72ffd5', dark: '#00a979', contrastText: '#03110d' },
    secondary: { main: '#9d7cff', light: '#c0adff', dark: '#6946c6' },
    success: { main: '#31e6a8' },
    warning: { main: '#ffbd59' },
    error: { main: '#ff6d83' },
    background: { default: '#030605', paper: '#090f0d' },
    text: { primary: '#f3faf7', secondary: '#94a49d' },
    divider: 'rgba(154,190,174,0.14)',
  },
  shape: { borderRadius: 18 },
  typography: {
    fontFamily: 'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    h3: { fontWeight: 850, letterSpacing: '-0.055em', lineHeight: 1.08 },
    h4: { fontWeight: 800, letterSpacing: '-0.045em' },
    h5: { fontWeight: 760, letterSpacing: '-0.03em' },
    h6: { fontWeight: 720, letterSpacing: '-0.02em' },
    button: { textTransform: 'none', fontWeight: 750, letterSpacing: '-0.01em' },
    overline: { letterSpacing: '0.18em', fontWeight: 700 },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        html: { colorScheme: 'dark' },
        body: {
          minHeight: '100vh',
          position: 'relative',
          overflowX: 'hidden',
          backgroundColor: '#030605',
          backgroundImage: 'radial-gradient(ellipse at 50% 0%, rgba(0,230,168,.105), transparent 36%), radial-gradient(ellipse at 92% 24%, rgba(112,76,255,.075), transparent 30%), radial-gradient(ellipse at 8% 72%, rgba(0,180,130,.055), transparent 28%)',
          backgroundAttachment: 'fixed',
        },
        'body::before': {
          content: '""',
          position: 'fixed',
          inset: 0,
          zIndex: 0,
          pointerEvents: 'none',
          opacity: 0.42,
          backgroundImage: 'radial-gradient(1.5px 1.5px at 8% 18%, rgba(255,255,255,.85) 98%, transparent), radial-gradient(1px 1px at 27% 72%, rgba(255,255,255,.75) 98%, transparent), radial-gradient(2px 2px at 63% 28%, rgba(255,255,255,.55) 98%, transparent), radial-gradient(1.5px 1.5px at 84% 64%, rgba(255,255,255,.7) 98%, transparent), radial-gradient(1px 1px at 47% 91%, rgba(255,255,255,.65) 98%, transparent), radial-gradient(1px 1px at 91% 12%, rgba(255,255,255,.65) 98%, transparent)',
          backgroundSize: '420px 360px',
          animation: 'star-drift 42s linear infinite, star-twinkle 5s ease-in-out infinite alternate',
        },
        '#root': { position: 'relative', zIndex: 1, minHeight: '100vh' },
        '@keyframes star-drift': { from: { transform: 'translate3d(0,0,0)' }, to: { transform: 'translate3d(-28px,36px,0)' } },
        '@keyframes star-twinkle': { from: { opacity: 0.22 }, to: { opacity: 0.52 } },
        '@media (prefers-reduced-motion: reduce)': {
          '*, *::before, *::after': { animationDuration: '0.01ms !important', animationIterationCount: '1 !important', scrollBehavior: 'auto !important' },
        },
        '*': { scrollbarWidth: 'thin', scrollbarColor: '#25483d transparent' },
        '::selection': { background: 'rgba(0,230,168,.28)', color: '#fff' },
      },
    },
    MuiAppBar: { styleOverrides: { root: { background: 'rgba(3,6,5,.78)', backgroundImage: 'none', borderBottom: '1px solid rgba(0,230,168,.13)', backdropFilter: 'blur(18px)' } } },
    MuiPaper: { styleOverrides: { root: { backgroundImage: 'linear-gradient(145deg, rgba(10,19,15,.94), rgba(5,11,8,.96))', border: '1px solid rgba(124,190,159,.15)', boxShadow: '0 16px 48px rgba(0,0,0,.28)' } } },
    MuiCard: { styleOverrides: { root: { backgroundImage: 'linear-gradient(145deg, rgba(12,23,18,.96), rgba(5,12,9,.97))', border: '1px solid rgba(0,230,168,.15)', boxShadow: '0 16px 48px rgba(0,0,0,.30), inset 0 1px 0 rgba(255,255,255,.025)', transition: 'transform .25s ease, border-color .25s ease, box-shadow .25s ease', '&:hover': { transform: 'translateY(-3px)', borderColor: 'rgba(0,230,168,.38)', boxShadow: '0 18px 52px rgba(0,230,168,.075), 0 18px 48px rgba(0,0,0,.32)' } } } },
    MuiButton: { styleOverrides: { root: { borderRadius: 13, paddingInline: 20, minHeight: 42 }, contained: { background: 'linear-gradient(110deg, #00d994, #00c9bd)', color: '#02110c', boxShadow: '0 0 24px rgba(0,230,168,.22)', '&:hover': { background: 'linear-gradient(110deg, #36f5b5, #24e3d0)', boxShadow: '0 0 34px rgba(0,230,168,.38)' }, '&.Mui-disabled': { color: 'rgba(0,0,0,.45)' } }, outlined: { borderColor: 'rgba(0,230,168,.32)', '&:hover': { borderColor: '#00e6a8', background: 'rgba(0,230,168,.06)' } } } },
    MuiChip: { styleOverrides: { root: { borderColor: 'rgba(0,230,168,.24)', backgroundColor: 'rgba(0,230,168,.045)' } } },
    MuiTextField: { defaultProps: { fullWidth: true, size: 'medium' } },
    MuiOutlinedInput: { styleOverrides: { root: { background: 'rgba(255,255,255,.018)', '& .MuiOutlinedInput-notchedOutline': { borderColor: 'rgba(151,186,168,.2)' }, '&:hover .MuiOutlinedInput-notchedOutline': { borderColor: 'rgba(0,230,168,.45)' }, '&.Mui-focused .MuiOutlinedInput-notchedOutline': { borderColor: neon, boxShadow: '0 0 0 3px rgba(0,230,168,.07)' } } } },
  },
});
