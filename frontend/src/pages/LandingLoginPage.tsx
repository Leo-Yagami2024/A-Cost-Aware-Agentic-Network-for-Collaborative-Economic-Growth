import { useEffect, useState } from 'react';
import { Sparkles, ArrowRight, Store, Users, TrendingUp, Lock } from 'lucide-react';
import { api, DemoAccount, UserRole } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function LandingLoginPage() {
  const { login, register } = useAuth();
  const [demos, setDemos] = useState<DemoAccount[]>([]);
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('bakery@guildforge.in');
  const [password, setPassword] = useState('demo123');
  const [displayName, setDisplayName] = useState('');
  const [businessName, setBusinessName] = useState('');
  const [role, setRole] = useState<UserRole>('business');
  const [category, setCategory] = useState('bakery');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.getDemoAccounts().then(setDemos).catch(() => {});
  }, []);

  const handlePersonaLogin = async (demoEmail: string) => {
    setError('');
    setLoading(true);
    try {
      await login(demoEmail, 'demo123');
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register({
          email,
          password,
          display_name: displayName,
          business_name: businessName,
          role,
          category,
          description: description || 'Independent local business in Pune.',
        });
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)', padding: '2rem 1.5rem' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '2rem' }}>
        {/* Hero */}
        <div className="card" style={{ padding: '2rem', background: 'linear-gradient(135deg, #0f172a 0%, #111827 60%, #0c233a 100%)', borderColor: 'rgba(56,189,248,0.3)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1.5rem' }}>
            <div style={{ maxWidth: 650 }}>
              <span className="badge badge-sky" style={{ marginBottom: '0.75rem' }}>
                <Sparkles size={13} /> Cost-Aware Agentic Network · Pune Local Guild
              </span>
              <h1 style={{ margin: '0 0 0.65rem 0', fontSize: '2.2rem', lineHeight: 1.15, letterSpacing: '-0.03em' }}>
                GuildForge: Independent Businesses. Collective Power.
              </h1>
              <p style={{ margin: 0, color: 'var(--muted)', fontSize: '1rem', lineHeight: 1.55 }}>
                Log in to your personalized workspace. Your personal AI agent discovers complementary local partners, negotiates deals within your mandate, and grows your Reach Score — while minimizing LLM token costs.
              </p>
            </div>
            <a href="#auth-section" className="btn" style={{ padding: '0.75rem 1.3rem', fontSize: '0.95rem', textDecoration: 'none' }}>
              Enter Workspace <ArrowRight size={16} />
            </a>
          </div>

          <div className="grid-3" style={{ marginTop: '1.5rem' }}>
            {[
              { icon: Store, title: '1. Personalized Ego-Network', desc: 'See your real 1st & 2nd-degree local connections plus AI-discovered virtual opportunities.' },
              { icon: Users, title: '2. Personal Agent Negotiation', desc: 'Your agent negotiates supply, distribution & creator collabs inside your strict budget mandate.' },
              { icon: TrendingUp, title: '3. Collaborative Reach Growth', desc: 'Turn confirmed deals into cross-promos, referral codes, and measurable Reach Score gains.' },
            ].map(({ icon: Icon, title, desc }) => (
              <div key={title} style={{ padding: '0.85rem', borderRadius: '0.6rem', background: 'rgba(11, 17, 32, 0.7)', border: '1px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontWeight: 600, fontSize: '0.9rem', marginBottom: '0.3rem' }}>
                  <Icon size={16} color="#38bdf8" /> {title}
                </div>
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)', lineHeight: 1.45 }}>{desc}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Auth Section */}
        <div id="auth-section" className="grid-2" style={{ alignItems: 'start' }}>
          {/* 8 Demo Persona Cards */}
          <div className="card">
            <div className="card-title">
              <Users size={18} color="#38bdf8" />
              <span>One-Click Demo Personas (Password: demo123)</span>
            </div>
            <div className="grid-2" style={{ gap: '0.65rem' }}>
              {demos.map((d) => (
                <button
                  key={d.email}
                  disabled={loading}
                  onClick={() => handlePersonaLogin(d.email)}
                  style={{
                    textAlign: 'left',
                    padding: '0.7rem',
                    borderRadius: '0.55rem',
                    background: d.is_new_user ? 'rgba(56,189,248,0.08)' : 'var(--bg)',
                    border: `1px solid ${d.is_new_user ? 'rgba(56,189,248,0.45)' : 'var(--border)'}`,
                    color: 'var(--text)',
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
                    <span className="badge badge-violet" style={{ textTransform: 'capitalize' }}>{d.role}</span>
                    {d.is_new_user && <span className="badge badge-confirmed">New User Journey</span>}
                  </div>
                  <div style={{ fontWeight: 600, fontSize: '0.86rem' }}>Log in as {d.display_name}</div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--muted)', marginTop: 2 }}>{d.entity_name}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Standard Login / Register Form */}
          <form className="card" onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div className="card-title" style={{ margin: 0 }}>
                <Lock size={17} color="#10b981" />
                <span>{mode === 'login' ? 'Sign In' : 'Create Account'}</span>
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
                onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
              >
                {mode === 'login' ? 'Create account' : 'Back to Sign In'}
              </button>
            </div>

            {mode === 'register' && (
              <>
                <div className="grid-2">
                  <div>
                    <label className="label">Your Name</label>
                    <input className="input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} required />
                  </div>
                  <div>
                    <label className="label">Business / Brand Name</label>
                    <input className="input" value={businessName} onChange={(e) => setBusinessName(e.target.value)} required />
                  </div>
                </div>
                <div className="grid-2">
                  <div>
                    <label className="label">Role</label>
                    <select className="select" value={role} onChange={(e) => setRole(e.target.value as UserRole)}>
                      <option value="business">Business</option>
                      <option value="freelancer">Freelancer</option>
                      <option value="influencer">Influencer</option>
                      <option value="supplier">Supplier</option>
                    </select>
                  </div>
                  <div>
                    <label className="label">Category</label>
                    <input className="input" value={category} onChange={(e) => setCategory(e.target.value)} />
                  </div>
                </div>
                <div>
                  <label className="label">Short Description</label>
                  <textarea className="textarea" style={{ minHeight: 60 }} value={description} onChange={(e) => setDescription(e.target.value)} />
                </div>
              </>
            )}

            <div>
              <label className="label">Email</label>
              <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </div>
            <div>
              <label className="label">Password</label>
              <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </div>

            {error && <div style={{ color: '#fb7185', fontSize: '0.82rem' }}>{error}</div>}

            <button className="btn" type="submit" disabled={loading}>
              {loading ? 'Authenticating...' : mode === 'login' ? 'Sign In to Workspace' : 'Create Account & Start Wizard'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
