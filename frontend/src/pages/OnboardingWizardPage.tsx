import { useState } from 'react';
import { CheckCircle2, Sparkles, ArrowRight, MapPin, Shield } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

const INTEREST_OPTIONS = [
  'suppliers',
  'distribution partners',
  'influencers',
  'freelancers',
  'cross-promo partners',
  'bulk procurement',
  'local customers',
];

export default function OnboardingWizardPage({ onComplete }: { onComplete: () => void }) {
  const { bundle, refreshMe, pushToast } = useAuth();
  const [step, setStep] = useState(1);
  const [businessName, setBusinessName] = useState(bundle?.entity?.name || 'New Store');
  const [role, setRole] = useState(bundle?.user?.role || 'business');
  const [category, setCategory] = useState('bakery');
  const [description, setDescription] = useState(
    'I run a home-based bakery in Kothrud specializing in customized celebration cakes, millet brownies, and festive dessert hampers.'
  );
  const [profilePreview, setProfilePreview] = useState<any>(null);
  const [confirmedAttrs, setConfirmedAttrs] = useState<string[]>([]);
  const [interests, setInterests] = useState<string[]>(['suppliers', 'cross-promo partners', 'influencers']);
  const [radiusKm, setRadiusKm] = useState(5);
  const [maxSpend, setMaxSpend] = useState(25000);
  const [minMargin, setMinMargin] = useState(15);
  const [maxRounds, setMaxRounds] = useState(3);
  const [autoApprove, setAutoApprove] = useState(10000);
  const [tone, setTone] = useState('collaborative');
  const [loading, setLoading] = useState(false);

  const runPreview = async () => {
    setLoading(true);
    try {
      const res = await api.previewProfile(description, category);
      setProfilePreview(res.profile);
      setConfirmedAttrs([
        ...(res.profile.confirmed_products || []),
        ...(res.profile.confirmed_intents || []),
      ]);
      setStep(2);
    } finally {
      setLoading(false);
    }
  };

  const toggleInterest = (val: string) => {
    setInterests((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  };

  const toggleAttr = (val: string) => {
    setConfirmedAttrs((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  };

  const finishWizard = async () => {
    setLoading(true);
    try {
      const res = await api.completeWizard({
        business_name: businessName,
        role,
        category,
        description,
        confirmed_attributes: confirmedAttrs,
        interests,
        radius_km: radiusKm,
        max_spend_inr: maxSpend,
        min_margin_pct: minMargin,
        max_rounds: maxRounds,
        auto_approve_threshold_inr: autoApprove,
        tone,
        enabled: true,
      });
      await refreshMe();
      pushToast('Onboarding Complete!', `Created ${res.virtual_edges_created} virtual partner suggestions.`);
      onComplete();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 780, margin: '0 auto' }}>
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <div className="card-title" style={{ margin: 0 }}>
            <Sparkles size={18} color="#38bdf8" />
            <span>New Store Onboarding Wizard — Step {step} of 4</span>
          </div>
          <div style={{ display: 'flex', gap: '0.35rem' }}>
            {[1, 2, 3, 4].map((s) => (
              <span
                key={s}
                style={{
                  width: 28,
                  height: 6,
                  borderRadius: 999,
                  background: s <= step ? 'var(--accent)' : 'var(--border)',
                }}
              />
            ))}
          </div>
        </div>

        {step === 1 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            <div className="grid-2">
              <div>
                <label className="label">Store / Brand Name</label>
                <input className="input" value={businessName} onChange={(e) => setBusinessName(e.target.value)} />
              </div>
              <div>
                <label className="label">Category</label>
                <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                  <option value="bakery">Bakery</option>
                  <option value="cafe">Cafe</option>
                  <option value="restaurant">Restaurant</option>
                  <option value="fitness_coach">Fitness Coach</option>
                  <option value="retail">Retail</option>
                  <option value="general">Auto-detect with Gemini</option>
                </select>
              </div>
            </div>
            <div>
              <label className="label">Describe your business in plain English</label>
              <textarea className="textarea" value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button className="btn" onClick={runPreview} disabled={loading}>
                {loading ? 'Analyzing with Gemini...' : 'Extract Profile'} <ArrowRight size={15} />
              </button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
            <div>
              <div className="label">Click attributes to confirm (green = confirmed, amber = AI inferred)</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                {[
                  ...(profilePreview?.confirmed_products || []),
                  ...(profilePreview?.inferred_products || []),
                  ...(profilePreview?.confirmed_intents || []),
                  ...(profilePreview?.inferred_intents || []),
                ].map((attr: string) => {
                  const active = confirmedAttrs.includes(attr);
                  return (
                    <button
                      key={attr}
                      type="button"
                      onClick={() => toggleAttr(attr)}
                      className={`badge ${active ? 'badge-confirmed' : 'badge-inferred'}`}
                      style={{ cursor: 'pointer' }}
                    >
                      {active && <CheckCircle2 size={12} />} {attr}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="label">What are you looking for?</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                {INTEREST_OPTIONS.map((opt) => {
                  const sel = interests.includes(opt);
                  return (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => toggleInterest(opt)}
                      className={`badge ${sel ? 'badge-sky' : 'badge-violet'}`}
                      style={{ cursor: 'pointer', opacity: sel ? 1 : 0.6 }}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <button className="btn btn-secondary" onClick={() => setStep(1)}>Back</button>
              <button className="btn" onClick={() => setStep(3)}>Next: Location <ArrowRight size={15} /></button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
            <div style={{ padding: '0.85rem', background: 'var(--bg)', borderRadius: '0.6rem', border: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <MapPin size={22} color="#38bdf8" />
              <div>
                <div style={{ fontWeight: 600 }}>Kothrud / Baner, Pune (18.5195° N, 73.8125° E)</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Local neighborhood cluster for cold-start discovery</div>
              </div>
            </div>
            <div>
              <label className="label">Partner Discovery Radius: {radiusKm} km</label>
              <input
                type="range"
                min={1}
                max={15}
                value={radiusKm}
                onChange={(e) => setRadiusKm(Number(e.target.value))}
                style={{ width: '100%' }}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <button className="btn btn-secondary" onClick={() => setStep(2)}>Back</button>
              <button className="btn" onClick={() => setStep(4)}>Next: Agent Mandate <ArrowRight size={15} /></button>
            </div>
          </div>
        )}

        {step === 4 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', color: 'var(--muted)', fontSize: '0.83rem' }}>
              <Shield size={16} color="#10b981" />
              <span>Your personal agent will strictly enforce these guardrails on every deal.</span>
            </div>
            <div className="grid-2">
              <div>
                <label className="label">Max Spend per Deal (₹)</label>
                <input className="input" type="number" value={maxSpend} onChange={(e) => setMaxSpend(Number(e.target.value))} />
              </div>
              <div>
                <label className="label">Auto-Approve Threshold (₹)</label>
                <input className="input" type="number" value={autoApprove} onChange={(e) => setAutoApprove(Number(e.target.value))} />
              </div>
              <div>
                <label className="label">Minimum Margin (%)</label>
                <input className="input" type="number" value={minMargin} onChange={(e) => setMinMargin(Number(e.target.value))} />
              </div>
              <div>
                <label className="label">Max Negotiation Rounds</label>
                <input className="input" type="number" value={maxRounds} onChange={(e) => setMaxRounds(Number(e.target.value))} />
              </div>
            </div>
            <div>
              <label className="label">Agent Tone</label>
              <select className="select" value={tone} onChange={(e) => setTone(e.target.value)}>
                <option value="collaborative">Collaborative & Relationship-First</option>
                <option value="firm">Firm on Price & Margin</option>
                <option value="fast">Fast Deal-Closer</option>
              </select>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <button className="btn btn-secondary" onClick={() => setStep(3)}>Back</button>
              <button className="btn btn-emerald" onClick={finishWizard} disabled={loading}>
                {loading ? 'Creating Virtual Network...' : 'Launch My Workspace'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
