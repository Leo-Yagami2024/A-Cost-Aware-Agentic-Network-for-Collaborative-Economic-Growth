import { useEffect, useState } from 'react';
import { Shield, Save } from 'lucide-react';
import { api, UserBundle } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function MandatePage() {
  const { refreshMe, pushToast } = useAuth();
  const [mandate, setMandate] = useState<UserBundle['mandate'] | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getMandate().then(setMandate).catch(() => {});
  }, []);

  if (!mandate) return <div className="card">Loading mandate...</div>;

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateMandate(mandate);
      await refreshMe();
      pushToast('Agent Mandate Updated', `Status: ${mandate.enabled ? 'Active' : 'Paused'}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="card" onSubmit={save} style={{ maxWidth: 700, display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
      <div className="card-title">
        <Shield size={18} color="#10b981" />
        <span>Personal Agent Mandate & Guardrails</span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem', background: 'var(--bg)', borderRadius: '0.55rem', border: '1px solid var(--border)' }}>
        <div>
          <div style={{ fontWeight: 600 }}>Autonomous Agent Status</div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Allow your agent to negotiate within these strict boundaries.</div>
        </div>
        <button
          type="button"
          className={`btn ${mandate.enabled ? 'btn-emerald' : 'btn-rose'}`}
          onClick={() =>
            setMandate({
              ...mandate,
              enabled: !mandate.enabled,
              agent_status: !mandate.enabled ? 'Active' : 'Paused',
            })
          }
        >
          {mandate.enabled ? 'Active' : 'Paused'}
        </button>
      </div>

      <div className="grid-2">
        <div>
          <label className="label">Max Spend per Deal (₹)</label>
          <input className="input" type="number" value={mandate.max_spend_inr} onChange={(e) => setMandate({ ...mandate, max_spend_inr: Number(e.target.value) })} />
        </div>
        <div>
          <label className="label">Auto-Approve Threshold (₹)</label>
          <input className="input" type="number" value={mandate.auto_approve_threshold_inr} onChange={(e) => setMandate({ ...mandate, auto_approve_threshold_inr: Number(e.target.value) })} />
        </div>
        <div>
          <label className="label">Minimum Margin (%)</label>
          <input className="input" type="number" value={mandate.min_margin_pct} onChange={(e) => setMandate({ ...mandate, min_margin_pct: Number(e.target.value) })} />
        </div>
        <div>
          <label className="label">Max Negotiation Rounds</label>
          <input className="input" type="number" value={mandate.max_rounds} onChange={(e) => setMandate({ ...mandate, max_rounds: Number(e.target.value) })} />
        </div>
        <div>
          <label className="label">Discovery Radius (km)</label>
          <input className="input" type="number" value={mandate.radius_km} onChange={(e) => setMandate({ ...mandate, radius_km: Number(e.target.value) })} />
        </div>
        <div>
          <label className="label">Negotiation Tone</label>
          <select className="select" value={mandate.tone} onChange={(e) => setMandate({ ...mandate, tone: e.target.value })}>
            <option value="collaborative">Collaborative</option>
            <option value="firm">Firm on Price</option>
            <option value="fast">Fast Closer</option>
          </select>
        </div>
      </div>

      <button className="btn" type="submit" disabled={saving}>
        <Save size={15} /> {saving ? 'Saving...' : 'Save Mandate'}
      </button>
    </form>
  );
}
