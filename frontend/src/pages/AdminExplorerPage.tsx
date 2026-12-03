import { useEffect, useRef, useState } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { Globe } from 'lucide-react';
import { api } from '../services/api';

const TYPE_COLORS: Record<string, string> = {
  business: '#38bdf8',
  freelancer: '#a78bfa',
  influencer: '#f59e0b',
  supplier: '#10b981',
};

export default function AdminExplorerPage() {
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  const boxRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(900);

  useEffect(() => {
    api.getGlobalGraph().then(setGraph).catch(() => {});
    const update = () => {
      if (boxRef.current) setWidth(boxRef.current.clientWidth);
    };
    update();
    window.addEventListener('resize', update);
    return () => window.removeEventListener('resize', update);
  }, []);

  return (
    <div className="card">
      <div className="card-title">
        <Globe size={18} color="#38bdf8" />
        <span>Admin Global Graph Explorer (/admin/explorer · {graph.nodes.length} nodes · {graph.edges.length} edges)</span>
      </div>
      <div ref={boxRef} style={{ background: '#070b14', borderRadius: '0.6rem', border: '1px solid var(--border)', height: 560, overflow: 'hidden' }}>
        <ForceGraph2D
          width={width}
          height={560}
          graphData={{ nodes: graph.nodes.map((n) => ({ ...n })), links: graph.edges.map((e) => ({ ...e })) }}
          nodeLabel={(n: any) => `${n.name} (${n.type} · ${n.category})`}
          nodeColor={(n: any) => TYPE_COLORS[n.type] || '#94a3b8'}
          linkColor={(l: any) => (l.is_virtual ? 'rgba(245, 158, 11, 0.5)' : 'rgba(148, 163, 184, 0.35)')}
          linkLineDash={(l: any) => (l.is_virtual ? [4, 4] : null)}
          backgroundColor="#070b14"
        />
      </div>
    </div>
  );
}
