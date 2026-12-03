import { AuthProvider, useAuth } from './context/AuthContext';
import LandingLoginPage from './pages/LandingLoginPage';
import WorkspaceShell from './components/WorkspaceShell';

function RootRouter() {
  const { bundle, loading } = useAuth();
  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted)' }}>
        Loading GuildForge...
      </div>
    );
  }
  return bundle ? <WorkspaceShell /> : <LandingLoginPage />;
}

export default function App() {
  return (
    <AuthProvider>
      <RootRouter />
    </AuthProvider>
  );
}
