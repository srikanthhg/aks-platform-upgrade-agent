import { AppBar, Avatar, Box, Button, Container, Stack, Toolbar, Typography } from '@mui/material';
import { AuthenticatedTemplate, UnauthenticatedTemplate, useMsal } from '@azure/msal-react';
import { BrowserRouter, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { Dashboard as DashboardIcon, Logout, Terminal } from '@mui/icons-material';
import Dashboard from './pages/Dashboard';
import Workflow from './pages/Workflow';
import ScheduledUpgrades from './pages/ScheduledUpgrades';

function Shell() {
  const { instance } = useMsal();
  const location = useLocation();
  const navigate = useNavigate();

  return (
    <Box minHeight="100vh">
      <AppBar position="sticky" elevation={0} color="transparent">
        <Toolbar sx={{ maxWidth: 1440, width: '100%', mx: 'auto', minHeight: { xs: 68, md: 76 }, px: { xs: 2, md: 3 } }}>
          <Avatar sx={{ bgcolor: 'rgba(0,230,168,.13)', color: 'primary.main', border: '1px solid rgba(0,230,168,.3)', boxShadow: '0 0 22px rgba(0,230,168,.16)', width: 42, height: 42, mr: 1.5, borderRadius: 2.5 }}>
            <Terminal />
          </Avatar>
          <Box sx={{ flexGrow: 1 }}>
            <Typography fontWeight={850} letterSpacing={-.5}>AKS <Box component="span" sx={{ color: 'primary.main', textShadow: '0 0 16px rgba(0,230,168,.55)' }}>Platform Agent</Box></Typography>
            <Typography variant="caption" color="text.secondary" sx={{ letterSpacing: '.16em', fontSize: 9 }}>AUTONOMOUS CLOUD OPERATIONS</Typography>
          </Box>
          <Button size="small" startIcon={<DashboardIcon />} color={location.pathname === '/' ? 'primary' : 'inherit'} onClick={() => navigate('/')}>Dashboard</Button>
          <Button size="small" color={location.pathname === '/scheduled-upgrades' ? 'primary' : 'inherit'} onClick={() => navigate('/scheduled-upgrades')} sx={{ mr: 1 }}>Schedules</Button>
          <Button size="small" startIcon={<Logout />} color="inherit" onClick={() => instance.logoutRedirect()} sx={{ ml: { xs: .5, sm: 1 } }}>Sign out</Button>
        </Toolbar>
      </AppBar>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/workflows/:id" element={<Workflow />} />
        <Route path="/scheduled-upgrades" element={<ScheduledUpgrades />} />
      </Routes>
      <Container maxWidth="xl" sx={{ py: 3 }}>
        <Typography variant="caption" color="text.disabled" sx={{ letterSpacing: '.12em' }}>AKS PLATFORM UPGRADE AGENT · SECURE OPERATIONS</Typography>
      </Container>
    </Box>
  );
}

export default function App() {
  const { instance } = useMsal();
  return (
    <BrowserRouter>
      <AuthenticatedTemplate><Shell /></AuthenticatedTemplate>
      <UnauthenticatedTemplate>
        <Box minHeight="100vh" display="grid" sx={{ placeItems: 'center', p: 3, background: 'radial-gradient(ellipse at 50% 42%, rgba(0,230,168,.10), transparent 38%)' }}>
          <Stack spacing={3} alignItems="center" textAlign="center" sx={{ maxWidth: 620 }}>
            <Avatar sx={{ width: 82, height: 82, bgcolor: 'rgba(0,230,168,.12)', color: 'primary.main', border: '1px solid rgba(0,230,168,.42)', boxShadow: '0 0 42px rgba(0,230,168,.20)', borderRadius: 3 }}><Terminal sx={{ fontSize: 43 }} /></Avatar>
            <Box>
              <Typography variant="overline" color="primary.main">SECURE KUBERNETES OPERATIONS</Typography>
              <Typography variant="h3" sx={{ mt: 1, fontSize: { xs: 40, md: 58 }, textShadow: '0 0 34px rgba(0,230,168,.14)' }}>Upgrade AKS.<br /><Box component="span" sx={{ background: 'linear-gradient(95deg, #4dffbd 5%, #00d9b7 48%, #a78bfa 95%)', backgroundClip: 'text', WebkitBackgroundClip: 'text', color: 'transparent', filter: 'drop-shadow(0 0 16px rgba(0,230,168,.20))' }}>Without the guesswork.</Box></Typography>
              <Typography color="text.secondary" sx={{ mt: 2, maxWidth: 500, mx: 'auto', lineHeight: 1.75 }}>Discover, validate and orchestrate Kubernetes upgrades through a secure, approval-driven workflow.</Typography>
            </Box>
            <Button size="large" variant="contained" onClick={() => instance.loginRedirect()} sx={{ px: 4, minHeight: 54, fontSize: 16 }}>Sign in with Microsoft Entra ID</Button>
            <Typography variant="caption" color="text.secondary" sx={{ letterSpacing: '.08em' }}>AUTHORIZED OPERATORS ONLY · MICROSOFT ENTRA ID</Typography>
          </Stack>
        </Box>
      </UnauthenticatedTemplate>
    </BrowserRouter>
  );
}
