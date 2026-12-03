import { useEffect, useState } from 'react';
import { Bell, CheckCircle2, Circle, Sparkles, TrendingUp, Zap } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import ConnectModal from '../components/ConnectModal';

export default function DashboardPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const { liveTick } = useAuth();
  const [data, setData] = useState<any>(null);
  const [checklist, setChecklist] = useState<any>(null);
  const [connectTarget, setConnectTarget] = useState<any>(null);

  const load = async () => {
    const [d, c] = await Promise.all([api.getDashboard(), api.getChecklist()]);
    setData(d);
    setChecklist(c);
  };

  useEffect(() => {
    load().catch(() => {});
  }, [liveTick]);

  if (!data) {
    return <div className="card">Loading your personalized workspace...</div>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.15rem' }}>
      {/* Greeting + Agent Summary */}
      <div className="card" style={{ background: 'linear-gradient(135deg, #111827 0%, #0f2036 100%)', borderColor: 'rgba(56,189,248,0.3)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
              <h2 style={{ margin: 0, fontSize: '1.35rem' }}>{data.greeting}</h2>
              <span className="badge badge-sky" style={{ textTransform: 'capitalize' }}>{data.role}</span>
            </div>
            <p style={{ margin: 0, color: 'var(--muted)', fontSize: '0.88rem' }}>{data.summary}</p>
          </div>
          {data.is_new_user && (
            <button className="btn" onClick={() => onNavigate('wizard')}>
              <Sparkles size={15} /> Complete Onboarding Wizard
            </button>
          )}
        </div>
      </div>

      {/* Role-specific KPI Cards */}
      <div className="grid-4">
        {data.kpis.map((kpi: any) => (
          <div key={kpi.label} className="card">
            <div className="label">{kpi.label}</div>
            <div style={{ fontSize: '1.55rem', fontWeight: 700, margin: '0.15rem 0' }}>{kpi.value}</div>
            <div style={{ fontSize: '0.76rem', color: 'var(--muted)' }}>{kpi.sub}</div>
          </div>
        ))}
      </div>

      {/* Grow My Reach Checklist */}
      {checklist && checklist.completed < checklist.total && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem' }}>
            <div className="card-title" style={{ margin: 0 }}>
              <TrendingUp size={17} color="#10b981" />
              <span>Grow My Reach Checklist ({checklist.completed}/{checklist.total})</span>
            </div>
            <span className="badge badge-confirmed">Reach Score: {checklist.reach.reach_score}/100</span>
          </div>
          <div className="grid-4">
            {checklist.steps.map((s: any) => (
              <div key={s.key} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.55rem', background: 'var(--bg)', borderRadius: '0.5rem', border: '1px solid var(--border)', fontSize: '0.8rem' }}>
                {s.done ? <CheckCircle2 size={16} color="#10b981" /> : <Circle size={16} color="#64748b" />}
                <span style={{ color: s.done ? 'var(--text)' : 'var(--muted)' }}>{s.label}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid-2">
        {/* Top 5 Recommended Connections */}
        <div className="card">
          <div className="card-title">
            <Sparkles size={17} color="#f59e0b" />
            <span>Top 5 Recommended Connections</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            {data.recommendations.map((r: any) => (
              <div key={r.entity_id} style={{ padding: '0.65rem', borderRadius: '0.55rem', background: 'var(--bg)', border: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem' }}>
                <div style={{ minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                    <strong style={{ fontSize: '0.88rem' }}>{r.name}</strong>
                    <span className="badge badge-violet">{r.relation_suggestion}</span>
                    <span className="badge badge-confirmed">{(r.breakdown.total_score * 100).toFixed(0)}%</span>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 3 }}>{r.why}</div>
                </div>
                <button
                  className="btn"
                  style={{ padding: '0.38rem 0.7rem', fontSize: '0.78rem', flexShrink: 0 }}
                  onClick={() =>
                    setConnectTarget({
                      id: r.entity_id,
                      name: r.name,
                      category: r.category,
                      relation: r.relation_suggestion,
                    })
                  }
                >
                  Connect
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Alerts & Activity Feed */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div className="card">
            <div className="card-title">
              <Zap size={17} color="#fb7185" />
              <span>Alerts</span>
            </div>
            {data.alerts.length === 0 ? (
              <div style={{ fontSize: '0.83rem', color: 'var(--muted)' }}>No urgent alerts right now.</div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {data.alerts.map((a: any, idx: number) => (
                  <div key={idx} style={{ padding: '0.6rem', borderRadius: '0.5rem', background: 'rgba(245, 158, 11, 0.08)', border: '1px solid rgba(245, 158, 11, 0.3)' }}>
                    <strong style={{ fontSize: '0.84rem' }}>{a.title}</strong>
                    <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 2 }}>{a.detail}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-title">
              <Bell size={17} color="#38bdf8" />
              <span>Recent Agent Activity</span>
            </div>
            {data.activity.length === 0 ? (
              <div style={{ fontSize: '0.83rem', color: 'var(--muted)' }}>
                No activity yet — connect with a partner to watch your agent in action!
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {data.activity.map((act: any) => (
                  <div key={act.id} style={{ padding: '0.55rem', borderRadius: '0.5rem', background: 'var(--bg)', border: '1px solid var(--border)' }}>
                    <div style={{ fontWeight: 600, fontSize: '0.83rem' }}>{act.title}</div>
                    <div style={{ fontSize: '0.77rem', color: 'var(--muted)', marginTop: 2 }}>{act.body}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {connectTarget && (
        <ConnectModal
          partner={connectTarget}
          onClose={() => setConnectTarget(null)}
          onStarted={() => onNavigate('inbox')}
        />
      )}
    </div>
  );
}
