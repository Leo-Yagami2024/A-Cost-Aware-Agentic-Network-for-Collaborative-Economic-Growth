import { useEffect, useState } from 'react';
import { CheckCircle2, XCircle, RefreshCw, ShieldAlert, Bot } from 'lucide-react';
import { api, NegotiationItem } from '../services/api';
import { useAuth } from '../context/AuthContext';

const STATE_BADGE: Record<string, string> = {
  CONFIRMED: 'badge-confirmed',
  AGREED: 'badge-confirmed',
  PENDING_APPROVAL: 'badge-inferred',
  COUNTERED: 'badge-sky',
  PROPOSED: 'badge-violet',
  REJECTED: 'badge-rose',
};

export default function AgentInboxPage() {
  const { liveTick, pushToast, refreshMe } = useAuth();
  const [items, setItems] = useState<NegotiationItem[]>([]);
  const [selected, setSelected] = useState<NegotiationItem | null>(null);
  const [counterPrice, setCounterPrice] = useState<number>(15000);
  const [counterTerms, setCounterTerms] = useState('Adjusted volume pricing');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const list = await api.getNegotiations();
    setItems(list);
    if (list.length > 0) {
      const current = selected ? list.find((i) => i.id === selected.id) : list[0];
      setSelected(current || list[0]);
      if (current) setCounterPrice(current.proposed_price_inr);
    }
  };

  useEffect(() => {
    load().catch(() => {});
  }, [liveTick]);

  const selectItem = async (item: NegotiationItem) => {
    setSelected(item);
    setCounterPrice(item.proposed_price_inr);
    try {
      const fresh = await api.getNegotiation(item.id);
      setSelected(fresh);
      setItems((prev) => prev.map((x) => (x.id === fresh.id ? fresh : x)));
    } catch {
      // ignore
    }
  };

  const handleApprove = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const res = await api.approveNegotiation(selected.id);
      pushToast('Deal Confirmed!', `Reach Score is now ${res.reach?.reach_score}/100`);
      await refreshMe();
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.rejectNegotiation(selected.id);
      pushToast('Negotiation Rejected');
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleCounter = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.counterNegotiation(selected.id, counterPrice, counterTerms);
      pushToast('Counteroffer Sent');
      await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '320px minmax(0, 1fr)', gap: '1.1rem' }}>
      {/* Left list */}
      <div className="card" style={{ padding: '0.75rem', maxHeight: 620, overflowY: 'auto' }}>
        <div className="card-title" style={{ marginBottom: '0.6rem' }}>
          <Bot size={17} color="#38bdf8" />
          <span>Agent Inbox ({items.length})</span>
        </div>

        {items.length === 0 ? (
          <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
            No negotiations yet. Click Connect on any partner in My Network or Opportunities.
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
            {items.map((item) => (
              <button
                key={item.id}
                onClick={() => selectItem(item)}
                style={{
                  textAlign: 'left',
                  padding: '0.65rem',
                  borderRadius: '0.55rem',
                  background: selected?.id === item.id ? 'rgba(56,189,248,0.12)' : 'var(--bg)',
                  border: `1px solid ${selected?.id === item.id ? 'rgba(56,189,248,0.45)' : 'var(--border)'}`,
                  color: 'var(--text)',
                  cursor: 'pointer',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                  <span className={`badge ${STATE_BADGE[item.state] || 'badge-violet'}`}>{item.state}</span>
                  {item.unread && <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#38bdf8' }} />}
                </div>
                <div style={{ fontWeight: 600, fontSize: '0.84rem' }}>{item.other_name}</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 2 }}>
                  {item.item_or_service} · ₹{item.proposed_price_inr.toLocaleString()}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Right pane */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
        {!selected ? (
          <div style={{ color: 'var(--muted)' }}>Select a negotiation thread to inspect agent rounds.</div>
        ) : (
          <>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', borderBottom: '1px solid var(--border)', paddingBottom: '0.75rem' }}>
              <div>
                <h3 style={{ margin: 0, fontSize: '1.08rem' }}>{selected.item_or_service}</h3>
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 2 }}>
                  With <strong>{selected.other_name}</strong> ({selected.direction}) · {selected.relation_type}
                </div>
              </div>
              <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
                <span className={`badge ${STATE_BADGE[selected.state] || 'badge-violet'}`}>{selected.state}</span>
                {selected.constraint_violations > 0 && (
                  <span className="badge badge-rose">
                    <ShieldAlert size={12} /> {selected.constraint_violations} Constraint Violation
                  </span>
                )}
              </div>
            </div>

            {/* Deal Summary Card */}
            <div className="grid-4">
              <div style={{ padding: '0.6rem', background: 'var(--bg)', borderRadius: '0.5rem', border: '1px solid var(--border)' }}>
                <div className="label">Current Offer</div>
                <div style={{ fontWeight: 700 }}>₹{selected.proposed_price_inr.toLocaleString()}</div>
              </div>
              <div style={{ padding: '0.6rem', background: 'var(--bg)', borderRadius: '0.5rem', border: '1px solid var(--border)' }}>
                <div className="label">Est. Savings</div>
                <div style={{ fontWeight: 700, color: '#34d399' }}>₹{selected.est_savings_inr.toLocaleString()}</div>
              </div>
              <div style={{ padding: '0.6rem', background: 'var(--bg)', borderRadius: '0.5rem', border: '1px solid var(--border)' }}>
                <div className="label">Margin / Delivery</div>
                <div style={{ fontWeight: 700 }}>{selected.margin_pct}% · {selected.delivery_days}d</div>
              </div>
              <div style={{ padding: '0.6rem', background: 'var(--bg)', borderRadius: '0.5rem', border: '1px solid var(--border)' }}>
                <div className="label">Reach Gain</div>
                <div style={{ fontWeight: 700, color: '#7dd3fc' }}>+{selected.reach_gain} pts</div>
              </div>
            </div>

            {/* Chat-style timeline */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', maxHeight: 270, overflowY: 'auto' }}>
              {selected.messages.map((m, i) => (
                <div
                  key={i}
                  style={{
                    padding: '0.65rem 0.85rem',
                    borderRadius: '0.6rem',
                    background: 'var(--bg)',
                    border: `1px solid ${m.valid ? 'var(--border)' : 'rgba(244,63,94,0.5)'}`,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', marginBottom: 4 }}>
                    <strong>Round {m.round} · {m.actor} ({m.action})</strong>
                    <span style={{ color: 'var(--muted)' }}>₹{m.price_inr?.toLocaleString()}</span>
                  </div>
                  <div style={{ fontSize: '0.82rem', color: '#e2e8f0' }}>{m.terms}</div>
                </div>
              ))}
            </div>

            {/* Action buttons */}
            {selected.state !== 'CONFIRMED' && selected.state !== 'REJECTED' && (
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.85rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
                  <input
                    className="input"
                    type="number"
                    style={{ width: 130 }}
                    value={counterPrice}
                    onChange={(e) => setCounterPrice(Number(e.target.value))}
                  />
                  <input
                    className="input"
                    style={{ flex: 1, minWidth: 180 }}
                    value={counterTerms}
                    onChange={(e) => setCounterTerms(e.target.value)}
                  />
                  <button className="btn btn-secondary" disabled={busy} onClick={handleCounter}>
                    <RefreshCw size={14} /> Counter
                  </button>
                </div>
                <div style={{ display: 'flex', gap: '0.6rem' }}>
                  <button className="btn btn-emerald" disabled={busy} onClick={handleApprove}>
                    <CheckCircle2 size={15} /> Approve & Confirm Deal
                  </button>
                  <button className="btn btn-rose" disabled={busy} onClick={handleReject}>
                    <XCircle size={15} /> Reject
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
