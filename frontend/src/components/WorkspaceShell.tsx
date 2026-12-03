import { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Network,
  Compass,
  Bot,
  Megaphone,
  Package,
  BarChart3,
  Shield,
  Bell,
  FastForward,
  LogOut,
  Globe,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api, UserRole } from '../services/api';
import DashboardPage from '../pages/DashboardPage';
import MyNetworkPage from '../pages/MyNetworkPage';
import StoreExplorerPage from '../pages/StoreExplorerPage';
import AgentInboxPage from '../pages/AgentInboxPage';
import MarketingStudioPage from '../pages/MarketingStudioPage';
import ProcurementInventoryPage from '../pages/ProcurementInventoryPage';
import MandatePage from '../pages/MandatePage';
import InsightsPage from '../pages/InsightsPage';
import OnboardingWizardPage from '../pages/OnboardingWizardPage';
import AdminExplorerPage from '../pages/AdminExplorerPage';

const ROLE_NAV: Record<UserRole, Array<{ key: string; label: string; icon: any }>> = {
  business: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'network', label: 'My Network', icon: Network },
    { key: 'opportunities', label: 'Opportunities', icon: Compass },
    { key: 'inbox', label: 'Agent Inbox', icon: Bot },
    { key: 'marketing', label: 'Marketing Studio', icon: Megaphone },
    { key: 'procurement', label: 'Procurement & Inventory', icon: Package },
    { key: 'insights', label: 'Insights', icon: BarChart3 },
    { key: 'mandate', label: 'Agent Mandate', icon: Shield },
  ],
  freelancer: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'network', label: 'My Network', icon: Network },
    { key: 'opportunities', label: 'Client Opportunities', icon: Compass },
    { key: 'inbox', label: 'Agent Inbox', icon: Bot },
    { key: 'marketing', label: 'Portfolio & Reach', icon: Megaphone },
    { key: 'insights', label: 'Earnings & Insights', icon: BarChart3 },
    { key: 'mandate', label: 'Agent Mandate', icon: Shield },
  ],
  influencer: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'network', label: 'My Network', icon: Network },
    { key: 'opportunities', label: 'Brand Matches', icon: Compass },
    { key: 'inbox', label: 'Agent Inbox', icon: Bot },
    { key: 'marketing', label: 'Campaigns & Calendar', icon: Megaphone },
    { key: 'insights', label: 'Earnings & Insights', icon: BarChart3 },
    { key: 'mandate', label: 'Agent Mandate', icon: Shield },
  ],
  supplier: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'network', label: 'My Network', icon: Network },
    { key: 'opportunities', label: 'Demand Radar', icon: Compass },
    { key: 'inbox', label: 'Agent Inbox', icon: Bot },
    { key: 'procurement', label: 'Catalogue & Pools', icon: Package },
    { key: 'insights', label: 'Insights', icon: BarChart3 },
    { key: 'mandate', label: 'Agent Mandate', icon: Shield },
  ],
};

export default function WorkspaceShell() {
  const { bundle, logout, refreshMe, pushToast } = useAuth();
  const [tab, setTab] = useState<string>(() =>
    bundle?.user.is_new_user ? 'wizard' : 'dashboard'
  );
  const [showNotifs, setShowNotifs] = useState(false);
  const [notifs, setNotifs] = useState<any[]>([]);

  useEffect(() => {
    if (bundle?.user.is_new_user) {
      setTab('wizard');
    } else if (tab === 'wizard' && !bundle?.user.is_new_user) {
      setTab('dashboard');
    }
  }, [bundle?.user.id]);

  const role = bundle?.user.role || 'business';
  const navItems = ROLE_NAV[role] || ROLE_NAV.business;

  const toggleNotifs = async () => {
    const next = !showNotifs;
    setShowNotifs(next);
    if (next) {
      const list = await api.getNotifications();
      setNotifs(list);
      await api.markNotificationsRead();
      await refreshMe();
    }
  };

  const runDemoFastForward = async () => {
    const res = await api.demoFastForward();
    pushToast('Demo Fast-Forward', `Progressed ${res.progressed_negotiations} negotiation(s)`);
    await refreshMe();
  };

  const agentStatus = bundle?.mandate?.enabled
    ? bundle.mandate.agent_status || 'Active'
    : 'Paused';

  return (
    <div className="layout-root">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <Sparkles size={19} color="#38bdf8" />
          <span>GuildForge</span>
        </div>

        <div style={{ padding: '0 0.5rem 0.75rem 0.5rem', fontSize: '0.76rem', color: 'var(--muted)' }}>
          <div style={{ fontWeight: 600, color: 'var(--text)' }}>{bundle?.entity?.name}</div>
          <div style={{ textTransform: 'capitalize' }}>{role} · {bundle?.entity?.category?.replace('_', ' ')}</div>
        </div>

        <nav className="sidebar-nav">
          {navItems.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              className={`side-item ${tab === key ? 'active' : ''}`}
              onClick={() => setTab(key)}
            >
              <Icon size={16} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.65rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <button
            className={`side-item ${tab === 'admin_explorer' ? 'active' : ''}`}
            onClick={() => setTab('admin_explorer')}
          >
            <Globe size={15} />
            <span>/admin/explorer</span>
          </button>
          <button className="side-item" onClick={logout}>
            <LogOut size={15} />
            <span>Switch Account / Logout</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', flexWrap: 'wrap' }}>
            <span className={`badge ${agentStatus === 'Paused' ? 'badge-rose' : 'badge-confirmed'}`}>
              Agent: {agentStatus}
            </span>
            <span className="badge badge-sky">
              Reach Score: {bundle?.reach?.reach_score ?? 0}/100
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', position: 'relative' }}>
            <button className="btn btn-secondary" style={{ padding: '0.38rem 0.7rem', fontSize: '0.78rem' }} onClick={runDemoFastForward}>
              <FastForward size={14} color="#f59e0b" /> Demo Fast-Forward
            </button>

            <button
              className="btn btn-secondary"
              style={{ padding: '0.4rem 0.6rem', position: 'relative' }}
              onClick={toggleNotifs}
            >
              <Bell size={15} />
              {(bundle?.unread_notifications || 0) > 0 && (
                <span style={{ position: 'absolute', top: -4, right: -4, background: '#f43f5e', color: '#fff', fontSize: '0.65rem', borderRadius: '999px', padding: '1px 5px', fontWeight: 700 }}>
                  {bundle?.unread_notifications}
                </span>
              )}
            </button>

            {showNotifs && (
              <div style={{ position: 'absolute', top: '110%', right: 0, width: 320, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '0.65rem', padding: '0.75rem', zIndex: 100, boxShadow: '0 12px 28px rgba(0,0,0,0.5)' }}>
                <div style={{ fontWeight: 600, fontSize: '0.84rem', marginBottom: '0.5rem' }}>Notifications</div>
                {notifs.length === 0 ? (
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>All caught up.</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', maxHeight: 260, overflowY: 'auto' }}>
                    {notifs.map((n) => (
                      <div key={n.id} style={{ padding: '0.45rem', background: 'var(--bg)', borderRadius: '0.45rem', fontSize: '0.77rem' }}>
                        <strong>{n.title}</strong>
                        <div style={{ color: 'var(--muted)', marginTop: 2 }}>{n.body}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        <main className="page-body">
          {tab === 'wizard' && <OnboardingWizardPage onComplete={() => setTab('network')} />}
          {tab === 'dashboard' && <DashboardPage onNavigate={setTab} />}
          {tab === 'network' && <MyNetworkPage onNavigate={setTab} />}
          {tab === 'opportunities' && <StoreExplorerPage onNavigate={setTab} />}
          {tab === 'inbox' && <AgentInboxPage />}
          {tab === 'marketing' && <MarketingStudioPage onNavigate={setTab} />}
          {tab === 'procurement' && <ProcurementInventoryPage />}
          {tab === 'insights' && <InsightsPage />}
          {tab === 'mandate' && <MandatePage />}
          {tab === 'admin_explorer' && <AdminExplorerPage />}
        </main>
      </div>
    </div>
  );
}
