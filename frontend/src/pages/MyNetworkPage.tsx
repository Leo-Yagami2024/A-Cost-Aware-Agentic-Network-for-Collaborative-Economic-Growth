import { useEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { Network as NetworkIcon, Search, Route, Sparkles, Layers } from 'lucide-react';
import { api, EgoLink, EgoNetworkResponse, EgoNode } from '../services/api';
import { useAuth } from '../context/AuthContext';
import ConnectModal from '../components/ConnectModal';

const TYPE_COLORS: Record<string, string> = {
  business: '#38bdf8',
  freelancer: '#a78bfa',
  influencer: '#f59e0b',
  supplier: '#10b981',
};

const COMM_COLORS = ['#38bdf8', '#10b981', '#f59e0b', '#a78bfa', '#f43f5e', '#2dd4bf'];

export default function MyNetworkPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const { liveTick } = useAuth();
  const [depth, setDepth] = useState<1 | 2>(2);
  const [data, setData] = useState<EgoNetworkResponse | null>(null);
  const [selected, setSelected] = useState<EgoNode | null>(null);
  const [hovered, setHovered] = useState<EgoNode | null>(null);
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [maxDist, setMaxDist] = useState(15);
  const [searchQuery, setSearchQuery] = useState('');
  const [highlightComm, setHighlightComm] = useState(false);
  const [pathIds, setPathIds] = useState<number[]>([]);
  const [pathNames, setPathNames] = useState<string[]>([]);
  const [connectTarget, setConnectTarget] = useState<any>(null);

  const fgRef = useRef<any>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const [dims, setDims] = useState({ width: 780, height: 520 });

  const load = async () => {
    const res = await api.getMyNetwork(depth);
    setData(res);
    if (selected) {
      const updated = res.nodes.find((n) => n.id === selected.id);
      if (updated) setSelected(updated);
    }
  };

  useEffect(() => {
    load().catch(() => {});
  }, [depth, liveTick]);

  useEffect(() => {
    const update = () => {
      if (boxRef.current) {
        setDims({ width: boxRef.current.clientWidth, height: 520 });
      }
    };
    update();
    window.addEventListener('resize', update);
    return () => window.removeEventListener('resize', update);
  }, []);

  const filtered = useMemo(() => {
    if (!data) return { nodes: [], links: [] };
    const allowedIds = new Set<number>([data.center_id]);
    data.nodes.forEach((n) => {
      if (n.id === data.center_id) return;
      if (typeFilter && n.type !== typeFilter) return;
      if (statusFilter && n.status !== statusFilter) return;
      if (n.distance_km > maxDist) return;
      allowedIds.add(n.id);
    });
    const nodes = data.nodes.filter((n) => allowedIds.has(n.id)).map((n) => ({ ...n }));
    const links = data.links
      .filter((l) => {
        const s = typeof l.source === 'object' ? l.source.id : l.source;
        const t = typeof l.target === 'object' ? l.target.id : l.target;
        return allowedIds.has(s) && allowedIds.has(t);
      })
      .map((l) => ({ ...l }));
    return { nodes, links };
  }, [data, typeFilter, statusFilter, maxDist]);

  const handleSearch = () => {
    if (!searchQuery.trim() || !fgRef.current) return;
    const match = filtered.nodes.find((n: any) =>
      n.name.toLowerCase().includes(searchQuery.toLowerCase())
    ) as any;
    if (match && match.x !== undefined) {
      fgRef.current.centerAt(match.x, match.y, 600);
      fgRef.current.zoom(2.2, 600);
      setSelected(match);
    }
  };

  const findPath = async (targetId: number) => {
    const res = await api.getShortestPath(targetId);
    setPathIds(res.path || []);
    setPathNames(res.path_names || []);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
      {/* Mini stats strip + Network effect */}
      {data && (
        <div className="grid-4">
          <div className="card" style={{ padding: '0.75rem' }}>
            <div className="label">Direct Connections</div>
            <div style={{ fontSize: '1.35rem', fontWeight: 700 }}>{data.stats.connections}</div>
          </div>
          <div className="card" style={{ padding: '0.75rem' }}>
            <div className="label">2nd-Degree Reach</div>
            <div style={{ fontSize: '1.35rem', fontWeight: 700 }}>{data.stats.second_degree_reach}</div>
          </div>
          <div className="card" style={{ padding: '0.75rem' }}>
            <div className="label">Reach Score</div>
            <div style={{ fontSize: '1.35rem', fontWeight: 700, color: '#34d399' }}>{data.stats.reach_score}/100</div>
          </div>
          <div className="card" style={{ padding: '0.75rem' }}>
            <div className="label">Network Effect</div>
            <div style={{ fontSize: '0.77rem', color: 'var(--muted)' }}>{data.network_effect.summary}</div>
          </div>
        </div>
      )}

      {/* Filter & Controls bar */}
      <div className="card" style={{ padding: '0.75rem 1rem', display: 'flex', flexWrap: 'wrap', gap: '0.65rem', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
          <div style={{ display: 'flex', border: '1px solid var(--border)', borderRadius: '0.45rem', overflow: 'hidden' }}>
            {[1, 2].map((d) => (
              <button
                key={d}
                onClick={() => setDepth(d as 1 | 2)}
                style={{
                  padding: '0.35rem 0.7rem',
                  border: 'none',
                  cursor: 'pointer',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  background: depth === d ? 'var(--accent)' : 'var(--bg)',
                  color: depth === d ? '#082f49' : 'var(--muted)',
                }}
              >
                {d} Hop{d > 1 ? 's' : ''}
              </button>
            ))}
          </div>

          <select className="select" style={{ width: 130 }} value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
            <option value="">All Types</option>
            <option value="business">Business</option>
            <option value="supplier">Supplier</option>
            <option value="influencer">Influencer</option>
            <option value="freelancer">Freelancer</option>
          </select>

          <select className="select" style={{ width: 140 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="confirmed">Confirmed</option>
            <option value="negotiating">Negotiating</option>
            <option value="virtual">Suggested</option>
          </select>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.76rem', color: 'var(--muted)' }}>
            <span>≤ {maxDist}km</span>
            <input type="range" min={1} max={15} value={maxDist} onChange={(e) => setMaxDist(Number(e.target.value))} style={{ width: 80 }} />
          </div>

          <button
            className={`btn ${highlightComm ? '' : 'btn-secondary'}`}
            style={{ padding: '0.36rem 0.65rem', fontSize: '0.76rem' }}
            onClick={() => setHighlightComm((v) => !v)}
          >
            <Layers size={13} /> Communities
          </button>
        </div>

        <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
          <input
            className="input"
            style={{ width: 170, padding: '0.36rem 0.6rem', fontSize: '0.78rem' }}
            placeholder="Zoom to node..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
          />
          <button className="btn btn-secondary" style={{ padding: '0.36rem 0.6rem' }} onClick={handleSearch}>
            <Search size={14} />
          </button>
        </div>
      </div>

      {pathNames.length > 0 && (
        <div className="card" style={{ padding: '0.55rem 0.9rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderColor: 'rgba(56,189,248,0.4)' }}>
          <span style={{ fontSize: '0.82rem' }}>
            <Route size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
            <strong>Shortest Path:</strong> {pathNames.join(' → ')}
          </span>
          <button className="btn btn-secondary" style={{ padding: '0.2rem 0.5rem', fontSize: '0.75rem' }} onClick={() => { setPathIds([]); setPathNames([]); }}>
            Clear
          </button>
        </div>
      )}

      {/* Main Canvas + Side Drawer */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 355px', gap: '1rem' }}>
        <div className="card" style={{ padding: '0.65rem', position: 'relative' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', fontSize: '0.74rem', color: 'var(--muted)', flexWrap: 'wrap', gap: '0.5rem' }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontWeight: 600, color: 'var(--text)' }}>
              <NetworkIcon size={15} color="#38bdf8" /> My Live Ego-Network
            </span>
            <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
              {Object.entries(TYPE_COLORS).map(([t, col]) => (
                <span key={t} style={{ display: 'inline-flex', alignItems: 'center', gap: 4, textTransform: 'capitalize' }}>
                  <span style={{ width: 9, height: 9, borderRadius: '50%', background: col }} /> {t}
                </span>
              ))}
              <span>— Confirmed</span>
              <span>- - Suggested</span>
              <span style={{ color: '#fbbf24' }}>••• Negotiating</span>
            </div>
          </div>

          <div ref={boxRef} style={{ background: '#070b14', borderRadius: '0.55rem', border: '1px solid var(--border)', overflow: 'hidden', height: 520, position: 'relative' }}>
            {hovered && (
              <div style={{ position: 'absolute', top: 10, left: 10, zIndex: 10, background: 'rgba(17,24,39,0.92)', border: '1px solid var(--border)', borderRadius: '0.5rem', padding: '0.45rem 0.65rem', fontSize: '0.76rem', pointerEvents: 'none' }}>
                <strong>{hovered.name}</strong> ({hovered.category}) · {hovered.distance_km} km · {hovered.relationship_type}
              </div>
            )}
            <ForceGraph2D
              ref={fgRef}
              width={dims.width}
              height={dims.height}
              graphData={filtered}
              backgroundColor="#070b14"
              linkLabel={(l: any) => `${l.relation_type} (${l.status})`}
              linkDirectionalParticles={(l: any) => (l.status === 'confirmed' || l.status === 'negotiating' ? 3 : 0)}
              linkDirectionalParticleWidth={2.5}
              linkDirectionalParticleSpeed={(l: any) => (l.status === 'negotiating' ? 0.012 : 0.005)}
              onNodeHover={(n: any) => setHovered(n || null)}
              onNodeClick={(n: any) => setSelected(n as EgoNode)}
              linkCanvasObject={(link: any, ctx) => {
                const start = link.source;
                const end = link.target;
                if (typeof start !== 'object' || typeof end !== 'object') return;
                const inPath = pathIds.includes(start.id) && pathIds.includes(end.id);
                ctx.save();
                ctx.beginPath();
                if (link.status === 'virtual') {
                  ctx.setLineDash([5, 5]);
                  ctx.strokeStyle = 'rgba(148, 163, 184, 0.45)';
                  ctx.lineWidth = 1.4;
                } else if (link.status === 'negotiating') {
                  ctx.setLineDash([3, 3]);
                  ctx.strokeStyle = '#f59e0b';
                  ctx.lineWidth = 2.4;
                } else {
                  ctx.setLineDash([]);
                  ctx.strokeStyle = inPath ? '#38bdf8' : 'rgba(16, 185, 129, 0.72)';
                  ctx.lineWidth = inPath ? 3.2 : 2.0;
                }
                ctx.moveTo(start.x, start.y);
                ctx.lineTo(end.x, end.y);
                ctx.stroke();
                ctx.restore();
              }}
              nodeCanvasObject={(node: any, ctx, globalScale) => {
                const isSelf = node.status === 'self';
                const reachBoost = isSelf ? ((data?.stats.reach_score || 20) / 100) * 6 : 0;
                const radius = isSelf ? 10 + reachBoost : node.hop === 1 ? 6 + (node.strength || 0.5) * 4 : 4.5;
                const baseColor = highlightComm
                  ? COMM_COLORS[node.community_id % COMM_COLORS.length]
                  : TYPE_COLORS[node.type] || '#94a3b8';

                ctx.save();
                ctx.globalAlpha = node.hop === 2 ? 0.55 : 1.0;

                // Soft glow for center node or highlighted path
                if (isSelf || pathIds.includes(node.id)) {
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, radius + 6, 0, 2 * Math.PI);
                  ctx.fillStyle = isSelf ? 'rgba(56, 189, 248, 0.22)' : 'rgba(16, 185, 129, 0.25)';
                  ctx.fill();
                }

                // Node body
                ctx.beginPath();
                ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
                ctx.fillStyle = baseColor;
                ctx.fill();

                // Ring color = relationship health
                ctx.lineWidth = 2 / globalScale;
                ctx.strokeStyle =
                  node.status === 'confirmed'
                    ? '#10b981'
                    : node.status === 'negotiating'
                    ? '#f59e0b'
                    : isSelf
                    ? '#ffffff'
                    : '#64748b';
                ctx.stroke();

                // Label
                const label = node.name.length > 20 ? node.name.slice(0, 18) + '…' : node.name;
                const fontSize = Math.max(9, 11 / globalScale);
                ctx.font = `${isSelf ? '600' : '400'} ${fontSize}px Inter, sans-serif`;
                ctx.textAlign = 'center';
                ctx.textBaseline = 'top';
                ctx.fillStyle = '#e2e8f0';
                ctx.fillText(label, node.x, node.y + radius + 3);
                ctx.restore();
              }}
            />
          </div>
        </div>

        {/* Side Drawer */}
        <div className="card" style={{ maxHeight: 590, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
          {!selected ? (
            <div style={{ color: 'var(--muted)', fontSize: '0.84rem' }}>
              Click any node in your network to view relationship details, shared audience, or start a negotiation.
            </div>
          ) : (
            <>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="badge badge-violet" style={{ textTransform: 'capitalize' }}>
                    {selected.type} · {selected.category.replace('_', ' ')}
                  </span>
                  <span className={`badge ${selected.status === 'confirmed' ? 'badge-confirmed' : selected.status === 'negotiating' ? 'badge-inferred' : 'badge-sky'}`}>
                    {selected.status}
                  </span>
                </div>
                <h3 style={{ margin: '0.45rem 0 0.2rem 0', fontSize: '1.05rem' }}>{selected.name}</h3>
                <p style={{ margin: 0, fontSize: '0.79rem', color: 'var(--muted)' }}>{selected.description}</p>
              </div>

              <div style={{ padding: '0.6rem', borderRadius: '0.5rem', background: 'var(--bg)', border: '1px solid var(--border)', fontSize: '0.8rem' }}>
                <div style={{ fontWeight: 600, marginBottom: 3, display: 'flex', alignItems: 'center', gap: 5 }}>
                  <Sparkles size={13} color="#f59e0b" /> Relationship Insight
                </div>
                <div style={{ color: '#7dd3fc' }}>{selected.why}</div>
                <div style={{ color: 'var(--muted)', marginTop: 4, fontSize: '0.75rem' }}>
                  {selected.relationship_type} · {selected.distance_km} km · Strength {(selected.strength * 100).toFixed(0)}%
                  {selected.deal_value > 0 ? ` · Deal ₹${selected.deal_value.toLocaleString()}` : ''}
                </div>
              </div>

              {selected.shared_audience.length > 0 && (
                <div>
                  <div className="label">Shared Audience & Intents</div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                    {selected.shared_audience.map((tag) => (
                      <span key={tag} className="badge badge-confirmed">{tag}</span>
                    ))}
                  </div>
                </div>
              )}

              {selected.status !== 'self' && (
                <>
                  <div>
                    <div className="label">Compatibility Breakdown</div>
                    {[
                      ['Audience', selected.breakdown.audience_overlap, '#38bdf8'],
                      ['Complementarity', selected.breakdown.complementarity, '#10b981'],
                      ['Geography', selected.breakdown.geo_compatibility, '#a78bfa'],
                      ['Mutual Benefit', selected.breakdown.economic_benefit, '#f59e0b'],
                      ['Risk', selected.breakdown.risk, '#f43f5e'],
                    ].map(([lbl, val, col]) => (
                      <div key={String(lbl)} style={{ marginBottom: '0.3rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--muted)' }}>
                          <span>{lbl}</span>
                          <span>{(Number(val) * 100).toFixed(0)}%</span>
                        </div>
                        <div className="bar-track">
                          <div className="bar-fill" style={{ width: `${Math.min(100, Number(val) * 100)}%`, background: String(col) }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', marginTop: '0.25rem' }}>
                    <button
                      className="btn"
                      style={{ flex: 1 }}
                      onClick={() =>
                        setConnectTarget({
                          id: selected.id,
                          name: selected.name,
                          category: selected.category,
                          relation: selected.relationship_type,
                        })
                      }
                    >
                      {selected.status === 'virtual' ? 'Connect' : 'Start Negotiation'}
                    </button>
                    <button
                      className="btn btn-secondary"
                      onClick={() => findPath(selected.id)}
                    >
                      <Route size={14} /> Path to...
                    </button>
                  </div>
                </>
              )}
            </>
          )}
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
