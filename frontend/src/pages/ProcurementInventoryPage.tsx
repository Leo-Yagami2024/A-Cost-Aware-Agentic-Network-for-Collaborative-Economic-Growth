import { useEffect, useState } from 'react';
import { Package, Layers, Zap } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function ProcurementInventoryPage() {
  const { bundle, pushToast } = useAuth();
  const [ws, setWs] = useState<any>(null);
  const [poolItem, setPoolItem] = useState('All-Purpose Flour');
  const [poolResult, setPoolResult] = useState<any>(null);
  const [spikeResult, setSpikeResult] = useState<any>(null);

  const load = () => {
    api.getWorkspaceData().then(setWs).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const createPool = async () => {
    const res = await api.procurePool(poolItem);
    setPoolResult(res);
    pushToast('Procurement Pool Formed', `Saved ₹${res.estimated_savings.toLocaleString()} (${res.discount_pct}% off)`);
    load();
  };

  const simulateSpike = async () => {
    const res = await api.simulateDemand({
      entity_id: bundle?.entity.id,
      item_name: poolItem,
      demand_delta: 65,
      description: 'Festival weekend demand surge',
    });
    setSpikeResult(res);
    pushToast('Demand Spike Simulated', res.shortage_detected ? 'Shortage detected & suppliers ranked' : 'Stock sufficient');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
      <div className="grid-2">
        <div className="card">
          <div className="card-title">
            <Package size={17} color="#38bdf8" />
            <span>{bundle?.user.role === 'supplier' ? 'My Catalogue & Stock' : 'My Inventory'}</span>
          </div>
          <table>
            <thead>
              <tr>
                <th>Item</th>
                <th>Stock</th>
                <th>Reorder</th>
                <th>Unit Price</th>
              </tr>
            </thead>
            <tbody>
              {(ws?.inventory || []).map((i: any) => (
                <tr key={i.id}>
                  <td><strong>{i.item_name}</strong></td>
                  <td style={{ color: i.stock <= i.reorder_level ? '#fb7185' : '#34d399' }}>
                    {i.stock} {i.unit}
                  </td>
                  <td>{i.reorder_level} {i.unit}</td>
                  <td>₹{i.unit_price}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          <div className="card-title">
            <Layers size={17} color="#10b981" />
            <span>Collective Procurement & Demand Spike</span>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <select className="select" style={{ flex: 1 }} value={poolItem} onChange={(e) => setPoolItem(e.target.value)}>
              <option value="All-Purpose Flour">All-Purpose Flour</option>
              <option value="Cake Boxes">Cake Boxes</option>
              <option value="Meal Containers">Meal Containers</option>
              <option value="Fresh Cream">Fresh Cream</option>
            </select>
            <button className="btn" onClick={createPool}>Form Collective Pool</button>
            <button className="btn btn-secondary" onClick={simulateSpike}>
              <Zap size={14} /> Simulate Spike
            </button>
          </div>

          {poolResult && (
            <div style={{ padding: '0.75rem', background: 'var(--bg)', borderRadius: '0.55rem', border: '1px solid rgba(16,185,129,0.4)' }}>
              <strong>{poolResult.name}</strong>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 4 }}>
                Members ({poolResult.member_ids.length}): {poolResult.member_names.join(', ')}
              </div>
              <div style={{ fontSize: '0.85rem', marginTop: 4 }}>
                Total Qty: <strong>{poolResult.total_quantity}</strong> · Discount: <strong style={{ color: '#34d399' }}>{poolResult.discount_pct}%</strong> · Est. Savings: <strong style={{ color: '#34d399' }}>₹{poolResult.estimated_savings.toLocaleString()}</strong>
              </div>
            </div>
          )}

          {spikeResult && (
            <div style={{ padding: '0.75rem', background: 'var(--bg)', borderRadius: '0.55rem', border: '1px solid var(--border)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                <strong>Shortage: {spikeResult.shortage_detected ? 'YES' : 'NO'}</strong>
                <span className={`badge ${spikeResult.gemini_invoked ? 'badge-violet' : 'badge-confirmed'}`}>
                  {spikeResult.gemini_invoked ? 'Gemini Tie-Break' : 'Deterministic'}
                </span>
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>{spikeResult.gemini_reason}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
