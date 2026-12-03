import { useEffect, useState } from 'react';
import { Compass, MapPin, Star } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import ConnectModal from '../components/ConnectModal';

export default function StoreExplorerPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const { bundle } = useAuth();
  const role = bundle?.user.role || 'business';
  const [stores, setStores] = useState<any[]>([]);
  const [entityType, setEntityType] = useState(
    role === 'influencer' || role === 'freelancer' || role === 'supplier' ? 'business' : ''
  );
  const [category, setCategory] = useState('');
  const [maxDist, setMaxDist] = useState(10);
  const [priceTier, setPriceTier] = useState('');
  const [connectTarget, setConnectTarget] = useState<any>(null);

  const load = async () => {
    const res = await api.exploreStores({
      entity_type: entityType,
      category,
      max_distance: maxDist,
      price_tier: priceTier,
    });
    setStores(res);
  };

  useEffect(() => {
    load().catch(() => {});
  }, [entityType, category, maxDist, priceTier]);

  const titleMap: Record<string, string> = {
    business: 'Opportunities & Store Explorer',
    freelancer: 'Client Opportunities (Local SMEs)',
    influencer: 'Brand Matches (Niche & Audience Fit)',
    supplier: 'Demand Radar (Businesses Needing Supply)',
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
      <div className="card">
        <div className="card-title">
          <Compass size={18} color="#38bdf8" />
          <span>{titleMap[role] || 'Store Explorer'}</span>
        </div>

        <div className="grid-4">
          <div>
            <label className="label">Partner Type</label>
            <select className="select" value={entityType} onChange={(e) => setEntityType(e.target.value)}>
              <option value="">All Types</option>
              <option value="business">Businesses</option>
              <option value="supplier">Suppliers</option>
              <option value="influencer">Influencers</option>
              <option value="freelancer">Freelancers</option>
            </select>
          </div>
          <div>
            <label className="label">Category Filter</label>
            <input className="input" placeholder="e.g. bakery, cafe, flour..." value={category} onChange={(e) => setCategory(e.target.value)} />
          </div>
          <div>
            <label className="label">Price Tier</label>
            <select className="select" value={priceTier} onChange={(e) => setPriceTier(e.target.value)}>
              <option value="">Any Tier</option>
              <option value="budget">Budget</option>
              <option value="mid">Mid</option>
              <option value="premium">Premium</option>
            </select>
          </div>
          <div>
            <label className="label">Max Distance: {maxDist} km</label>
            <input type="range" min={1} max={15} value={maxDist} onChange={(e) => setMaxDist(Number(e.target.value))} style={{ width: '100%' }} />
          </div>
        </div>
      </div>

      <div className="grid-3">
        {stores.map((s) => (
          <div key={s.entity_id} className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '0.75rem' }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                <span className="badge badge-violet" style={{ textTransform: 'capitalize' }}>
                  {s.type} · {s.category.replace('_', ' ')}
                </span>
                <span className="badge badge-confirmed">{(s.breakdown.total_score * 100).toFixed(0)}% Match</span>
              </div>
              <h3 style={{ margin: '0.2rem 0', fontSize: '1rem' }}>{s.name}</h3>
              <p style={{ margin: '0.25rem 0', fontSize: '0.79rem', color: 'var(--muted)', lineHeight: 1.4 }}>
                {s.description}
              </p>
              <div style={{ fontSize: '0.78rem', color: '#7dd3fc', marginTop: '0.4rem' }}>
                Why: {s.why}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid var(--border)', paddingTop: '0.6rem' }}>
              <div style={{ display: 'flex', gap: '0.65rem', fontSize: '0.76rem', color: 'var(--muted)' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                  <MapPin size={12} /> {s.distance_km} km
                </span>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                  <Star size={12} color="#f59e0b" /> {s.rating}
                </span>
                <span>{s.price_tier}</span>
              </div>
              <button
                className="btn"
                style={{ padding: '0.38rem 0.75rem', fontSize: '0.78rem' }}
                onClick={() =>
                  setConnectTarget({
                    id: s.entity_id,
                    name: s.name,
                    category: s.category,
                    relation: s.relation_suggestion,
                  })
                }
              >
                Connect
              </button>
            </div>
          </div>
        ))}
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
