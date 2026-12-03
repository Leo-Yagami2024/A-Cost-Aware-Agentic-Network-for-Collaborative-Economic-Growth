import { useState } from 'react';
import { X, Send } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function ConnectModal({
  partner,
  onClose,
  onStarted,
}: {
  partner: { id: number; name: string; category?: string; relation?: string };
  onClose: () => void;
  onStarted?: (negId: number) => void;
}) {
  const { pushToast, refreshMe } = useAuth();
  const [goal, setGoal] = useState(
    partner.relation === 'SUPPLIES'
      ? 'supply'
      : partner.relation === 'PROMOTES'
      ? 'cross_promo'
      : 'distribution'
  );
  const [item, setItem] = useState(`${partner.category || 'Guild'} Partnership with ${partner.name}`);
  const [budget, setBudget] = useState(15000);
  const [quantity, setQuantity] = useState(50);
  const [terms, setTerms] = useState('Net-7 settlement, local Pune delivery within 2 days.');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const neg = await api.startNegotiation({
        partner_id: partner.id,
        item_or_service: item,
        goal,
        relation_type: partner.relation || 'COMPLEMENTS',
        quantity,
        max_spend_inr: budget,
        terms,
      });
      pushToast('Agent Negotiation Started', `${partner.name} · State: ${neg.state}`);
      await refreshMe();
      onStarted?.(neg.id);
      onClose();
    } catch (err: any) {
      pushToast('Error', err.message || 'Could not start negotiation');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
          <h3 style={{ margin: 0, fontSize: '1.05rem' }}>Connect with {partner.name}</h3>
          <button className="btn btn-secondary" style={{ padding: '0.3rem 0.45rem' }} onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div>
            <label className="label">Collaboration Goal</label>
            <select className="select" value={goal} onChange={(e) => setGoal(e.target.value)}>
              <option value="supply">Supply / Bulk Procurement</option>
              <option value="cross_promo">Cross-Promotion / Creator Collab</option>
              <option value="distribution">Product Distribution</option>
              <option value="referral">Customer Referral Exchange</option>
            </select>
          </div>

          <div>
            <label className="label">Item or Service</label>
            <input className="input" value={item} onChange={(e) => setItem(e.target.value)} required />
          </div>

          <div className="grid-2">
            <div>
              <label className="label">Max Budget (₹)</label>
              <input className="input" type="number" value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
            </div>
            <div>
              <label className="label">Quantity / Units</label>
              <input className="input" type="number" value={quantity} onChange={(e) => setQuantity(Number(e.target.value))} />
            </div>
          </div>

          <div>
            <label className="label">Terms & Notes for Your Agent</label>
            <textarea className="textarea" style={{ minHeight: 64 }} value={terms} onChange={(e) => setTerms(e.target.value)} />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.25rem' }}>
            <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn" disabled={loading}>
              <Send size={14} /> {loading ? 'Dispatching Agent...' : 'Send Agent Proposal'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
