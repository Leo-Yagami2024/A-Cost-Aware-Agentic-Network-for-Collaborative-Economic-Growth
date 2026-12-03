import { useEffect, useState } from 'react';
import { Megaphone, Calendar, BarChart2, Users, Sparkles, Send } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import ConnectModal from '../components/ConnectModal';

export default function MarketingStudioPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const { pushToast, liveTick } = useAuth();
  const [subTab, setSubTab] = useState<'studio' | 'influencers' | 'calendar' | 'analytics'>('studio');
  const [overview, setOverview] = useState<any>(null);
  const [goal, setGoal] = useState('cross-promo');
  const [partnerId, setPartnerId] = useState<number | ''>('');
  const [offerText, setOfferText] = useState('15% off weekend guild bundle');
  const [budget, setBudget] = useState(8000);
  const [partners, setPartners] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [connectTarget, setConnectTarget] = useState<any>(null);

  const load = async () => {
    const [ov, stores] = await Promise.all([
      api.getMarketingOverview(),
      api.exploreStores({ max_distance: 10 }),
    ]);
    setOverview(ov);
    setPartners(stores.slice(0, 12));
  };

  useEffect(() => {
    load().catch(() => {});
  }, [liveTick]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.createCampaign({
        goal,
        partner_id: partnerId ? Number(partnerId) : null,
        budget_inr: budget,
        offer_text: offerText,
      });
      pushToast('Campaign Generated!', `Code ${res.campaign.referral_code} created (${res.campaign.tokens_used} tokens)`);
      await load();
    } finally {
      setLoading(false);
    }
  };

  const simulatePublish = async (postId: number) => {
    await api.updatePost(postId, { status: 'published' });
    pushToast('Post Published (Simulated)', 'Reach metrics updated.');
    await load();
  };

  const movePostDay = async (postId: number, day: number) => {
    await api.updatePost(postId, { scheduled_day: day });
    pushToast('Calendar Updated', `Moved post to Day ${day}`);
    await load();
  };

  const latestCamp = overview?.campaigns?.[0];
  const totalImp = (overview?.posts || []).reduce((s: number, p: any) => s + (p.impressions || 0), 0);
  const totalClicks = (overview?.posts || []).reduce((s: number, p: any) => s + (p.clicks || 0), 0);
  const totalRedeem = (overview?.referral_codes || []).reduce((s: number, r: any) => s + (r.redemptions || 0), 0);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
      <div className="card" style={{ padding: '0.65rem 1rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
        {[
          { k: 'studio', label: 'Campaign & Cross-Promo Studio', icon: Megaphone },
          { k: 'influencers', label: 'Influencer Match', icon: Users },
          { k: 'calendar', label: '30-Day Content Calendar', icon: Calendar },
          { k: 'analytics', label: 'Reach Analytics', icon: BarChart2 },
        ].map(({ k, label, icon: Icon }) => (
          <button
            key={k}
            className={`btn ${subTab === k ? '' : 'btn-secondary'}`}
            style={{ padding: '0.42rem 0.8rem', fontSize: '0.8rem' }}
            onClick={() => setSubTab(k as any)}
          >
            <Icon size={14} /> {label}
          </button>
        ))}
      </div>

      {subTab === 'studio' && (
        <div className="grid-2">
          <form className="card" onSubmit={handleGenerate} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div className="card-title">
              <Sparkles size={17} color="#38bdf8" />
              <span>Generate Multi-Platform Campaign & Cross-Promo</span>
            </div>
            <div className="grid-2">
              <div>
                <label className="label">Campaign Goal</label>
                <select className="select" value={goal} onChange={(e) => setGoal(e.target.value)}>
                  <option value="cross-promo">Cross-Promo with Partner</option>
                  <option value="launch">New Product Launch</option>
                  <option value="festival">Pune Festival Special</option>
                  <option value="clearance">Weekend Clearance</option>
                </select>
              </div>
              <div>
                <label className="label">Budget (₹)</label>
                <input className="input" type="number" value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
              </div>
            </div>
            <div>
              <label className="label">Reciprocal Partner (Optional)</label>
              <select className="select" value={partnerId} onChange={(e) => setPartnerId(e.target.value ? Number(e.target.value) : '')}>
                <option value="">Solo / Local Guild Campaign</option>
                {partners.map((p) => (
                  <option key={p.entity_id} value={p.entity_id}>
                    {p.name} ({p.category})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label">Shared Referral Offer</label>
              <input className="input" value={offerText} onChange={(e) => setOfferText(e.target.value)} />
            </div>
            <button className="btn" type="submit" disabled={loading}>
              <Megaphone size={15} /> {loading ? 'Generating with Gemini...' : 'Generate Campaign & Referral Code'}
            </button>

            {(overview?.referral_codes || []).length > 0 && (
              <div style={{ marginTop: '0.4rem' }}>
                <div className="label">Active Referral Codes</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                  {overview.referral_codes.map((rc: any) => (
                    <span key={rc.id} className="badge badge-confirmed">
                      {rc.code} · {rc.redemptions} redemptions
                    </span>
                  ))}
                </div>
              </div>
            )}
          </form>

          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div className="card-title" style={{ margin: 0 }}>Platform Preview Cards</div>
              {latestCamp && <span className="badge badge-violet">{latestCamp.tokens_used} tokens</span>}
            </div>
            {!latestCamp ? (
              <div style={{ color: 'var(--muted)', fontSize: '0.84rem' }}>Generate a campaign to preview Instagram, WhatsApp, and Google Business posts.</div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                <div style={{ padding: '0.75rem', borderRadius: '0.6rem', background: 'var(--bg)', border: '1px solid var(--border)' }}>
                  <div className="badge badge-rose" style={{ marginBottom: 5 }}>Instagram Caption & Reel</div>
                  <div style={{ fontSize: '0.82rem' }}>{latestCamp.platform_content.instagram_caption}</div>
                  <div style={{ fontSize: '0.75rem', color: '#7dd3fc', marginTop: 4 }}>
                    {(latestCamp.platform_content.hashtags || []).join(' ')}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 4 }}>
                    Reel Idea: {latestCamp.platform_content.reel_idea}
                  </div>
                </div>
                <div style={{ padding: '0.75rem', borderRadius: '0.6rem', background: 'var(--bg)', border: '1px solid var(--border)' }}>
                  <div className="badge badge-confirmed" style={{ marginBottom: 5 }}>WhatsApp Broadcast</div>
                  <div style={{ fontSize: '0.82rem' }}>{latestCamp.platform_content.whatsapp_broadcast}</div>
                </div>
                <div style={{ padding: '0.75rem', borderRadius: '0.6rem', background: 'var(--bg)', border: '1px solid var(--border)' }}>
                  <div className="badge badge-sky" style={{ marginBottom: 5 }}>Google Business Post</div>
                  <div style={{ fontSize: '0.82rem' }}>{latestCamp.platform_content.google_business_post}</div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {subTab === 'influencers' && (
        <div className="grid-3">
          {(overview?.influencers || []).map((inf: any) => (
            <div key={inf.id} className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '0.7rem' }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span className="badge badge-inferred">{inf.niche.replace('_', ' ')}</span>
                  <span className="badge badge-confirmed">{inf.estimated_roi_x}x Est. ROI</span>
                </div>
                <h3 style={{ margin: '0.25rem 0', fontSize: '1rem' }}>{inf.name}</h3>
                <p style={{ margin: 0, fontSize: '0.78rem', color: 'var(--muted)' }}>{inf.description}</p>
              </div>
              <div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.4rem', fontSize: '0.76rem', marginBottom: '0.6rem' }}>
                  <div>Followers: <strong>{inf.follower_count.toLocaleString()}</strong></div>
                  <div>Pune Local: <strong>{inf.local_audience_pct}%</strong></div>
                  <div>Eng. Rate: <strong>{inf.engagement_rate}%</strong></div>
                  <div>Est. Cost: <strong>₹{inf.estimated_cost_inr.toLocaleString()}</strong></div>
                </div>
                <button
                  className="btn"
                  style={{ width: '100%' }}
                  onClick={() =>
                    setConnectTarget({
                      id: inf.id,
                      name: inf.name,
                      category: 'influencer_collab',
                      relation: 'PROMOTES',
                    })
                  }
                >
                  <Send size={14} /> Send Collaboration Proposal
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {subTab === 'calendar' && (
        <div className="card">
          <div className="card-title">30-Day Content Calendar (Simulated Scheduling & Publish)</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            {(overview?.posts || []).map((p: any) => (
              <div key={p.id} style={{ padding: '0.7rem', background: 'var(--bg)', borderRadius: '0.55rem', border: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.65rem' }}>
                <div style={{ flex: 1, minWidth: 220 }}>
                  <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center', marginBottom: 3 }}>
                    <span className="badge badge-violet">{p.platform}</span>
                    <span className={`badge ${p.status === 'published' ? 'badge-confirmed' : 'badge-inferred'}`}>{p.status}</span>
                    <span style={{ fontSize: '0.76rem', color: 'var(--muted)' }}>Day {p.scheduled_day}</span>
                  </div>
                  <div style={{ fontSize: '0.82rem' }}>{p.content}</div>
                </div>
                <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
                  <select
                    className="select"
                    style={{ width: 95 }}
                    value={p.scheduled_day}
                    onChange={(e) => movePostDay(p.id, Number(e.target.value))}
                  >
                    {Array.from({ length: 30 }, (_, i) => i + 1).map((d) => (
                      <option key={d} value={d}>Day {d}</option>
                    ))}
                  </select>
                  {p.status !== 'published' && (
                    <button className="btn btn-emerald" style={{ padding: '0.38rem 0.7rem', fontSize: '0.78rem' }} onClick={() => simulatePublish(p.id)}>
                      Publish
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'analytics' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div className="grid-4">
            <div className="card">
              <div className="label">Simulated Impressions</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 700 }}>{totalImp.toLocaleString()}</div>
            </div>
            <div className="card">
              <div className="label">Total Clicks</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 700 }}>{totalClicks.toLocaleString()}</div>
            </div>
            <div className="card">
              <div className="label">Referral Redemptions</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#34d399' }}>{totalRedeem}</div>
            </div>
            <div className="card">
              <div className="label">Active Campaigns</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 700 }}>{(overview?.campaigns || []).length}</div>
            </div>
          </div>

          <div className="card">
            <div className="card-title">Reach Score & Engagement Trend</div>
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: '0.75rem', height: 170, paddingTop: '1rem' }}>
              {(overview?.reach_trend || []).map((pt: any, idx: number) => (
                <div key={idx} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontSize: '0.72rem', color: '#34d399', fontWeight: 600 }}>{pt.reach_score}</span>
                  <div style={{ width: '100%', maxWidth: 42, height: `${Math.max(12, pt.reach_score * 1.2)}px`, background: 'linear-gradient(180deg, #38bdf8, #10b981)', borderRadius: '0.35rem 0.35rem 0 0' }} />
                  <span style={{ fontSize: '0.7rem', color: 'var(--muted)' }}>{pt.day}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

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
