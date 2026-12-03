import { useEffect, useState } from 'react';
import { BarChart3, Play, RefreshCw } from 'lucide-react';
import { api } from '../services/api';

function CompareBar({
  label,
  baselineVal,
  gfVal,
  unit,
}: {
  label: string;
  baselineVal: number;
  gfVal: number;
  unit: string;
}) {
  const max = Math.max(1, baselineVal, gfVal);
  return (
    <div style={{ padding: '0.75rem', background: 'var(--bg)', borderRadius: '0.55rem', border: '1px solid var(--border)' }}>
      <div style={{ fontSize: '0.84rem', fontWeight: 600, marginBottom: '0.5rem' }}>{label}</div>
      <div style={{ marginBottom: '0.45rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--muted)', marginBottom: 3 }}>
          <span>LLM-Heavy Baseline</span>
          <strong style={{ color: '#fb7185' }}>{baselineVal.toLocaleString()} {unit}</strong>
        </div>
        <div className="bar-track">
          <div className="bar-fill" style={{ width: `${(baselineVal / max) * 100}%`, background: '#f43f5e' }} />
        </div>
      </div>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--muted)', marginBottom: 3 }}>
          <span>GuildForge Hybrid</span>
          <strong style={{ color: '#34d399' }}>{gfVal.toLocaleString()} {unit}</strong>
        </div>
        <div className="bar-track">
          <div className="bar-fill" style={{ width: `${(gfVal / max) * 100}%`, background: '#10b981' }} />
        </div>
      </div>
    </div>
  );
}

export default function InsightsPage() {
  const [metrics, setMetrics] = useState<any>(null);
  const [bench, setBench] = useState<any>(null);
  const [running, setRunning] = useState(false);

  const loadMetrics = () => {
    api.getCostMetrics().then(setMetrics).catch(() => {});
  };

  useEffect(() => {
    loadMetrics();
  }, []);

  const runBench = async () => {
    setRunning(true);
    try {
      const b = await api.runBenchmark(1, 5);
      setBench(b);
      loadMetrics();
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
      <div className="grid-4">
        <div className="card">
          <div className="label">Total Logged LLM Calls</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 700 }}>{metrics?.total_calls ?? 0}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
            Cache hits: {metrics?.cache_hits ?? 0} · Fallbacks: {metrics?.fallback_calls ?? 0}
          </div>
        </div>
        <div className="card">
          <div className="label">Total Tokens (In / Out)</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 700 }}>
            {((metrics?.total_tokens_in ?? 0) + (metrics?.total_tokens_out ?? 0)).toLocaleString()}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
            In: {metrics?.total_tokens_in ?? 0} · Out: {metrics?.total_tokens_out ?? 0}
          </div>
        </div>
        <div className="card">
          <div className="label">Avg Latency & Cost</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 700 }}>{metrics?.avg_latency_ms ?? 0} ms</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Est. API cost: ${metrics?.estimated_cost_usd ?? 0}</div>
        </div>
        <div className="card">
          <div className="label">Constraint Violations</div>
          <div style={{ fontSize: '1.45rem', fontWeight: 700, color: (metrics?.constraint_violations ?? 0) > 0 ? '#fb7185' : '#34d399' }}>
            {metrics?.constraint_violations ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Rejected post-LLM</div>
        </div>
      </div>

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div className="card-title" style={{ margin: 0 }}>
            <BarChart3 size={18} color="#38bdf8" />
            <span>Cost-Aware Benchmark: LLM-Heavy Baseline vs GuildForge Hybrid</span>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button className="btn btn-secondary" onClick={loadMetrics}><RefreshCw size={14} /> Refresh</button>
            <button className="btn" onClick={runBench} disabled={running}>
              <Play size={14} /> {running ? 'Running...' : 'Run Benchmark'}
            </button>
          </div>
        </div>

        {!bench ? (
          <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
            Click <strong>Run Benchmark</strong> to measure token savings, API call reduction, latency speedup, and Precision@5 against ground truth.
          </div>
        ) : (
          <>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.85rem' }}>
              <span className="badge badge-confirmed">Target: {bench.business_name}</span>
              <span className="badge badge-confirmed">Token Savings: {bench.token_savings_pct}%</span>
              <span className="badge badge-violet">Speedup: {bench.latency_speedup}x</span>
              <span className="badge badge-inferred">
                Precision@{bench.k}: Baseline {(bench.baseline.precision_at_k * 100).toFixed(0)}% vs GuildForge {(bench.guildforge.precision_at_k * 100).toFixed(0)}%
              </span>
            </div>
            <div className="grid-3">
              <CompareBar label="Total Tokens" baselineVal={bench.baseline.total_tokens} gfVal={bench.guildforge.total_tokens} unit="tokens" />
              <CompareBar label="API Calls" baselineVal={bench.baseline.api_calls} gfVal={bench.guildforge.api_calls} unit="calls" />
              <CompareBar label="Latency" baselineVal={bench.baseline.latency_ms} gfVal={bench.guildforge.latency_ms} unit="ms" />
            </div>
          </>
        )}
      </div>

      <div className="card">
        <div className="card-title">Recent LLM & Cache Logs</div>
        <div style={{ overflowX: 'auto' }}>
          <table>
            <thead>
              <tr>
                <th>Task</th>
                <th>Agent</th>
                <th>Model</th>
                <th>Tokens (In/Out)</th>
                <th>Latency</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {(metrics?.recent_logs || []).map((log: any) => (
                <tr key={log.id}>
                  <td><strong>{log.task_type}</strong></td>
                  <td>{log.agent_id}</td>
                  <td>{log.model}</td>
                  <td>{log.tokens_in} / {log.tokens_out}</td>
                  <td>{log.latency_ms} ms</td>
                  <td>
                    {log.cache_hit ? (
                      <span className="badge badge-confirmed">Cache Hit</span>
                    ) : log.fallback_used ? (
                      <span className="badge badge-inferred">Fallback</span>
                    ) : log.constraint_violation ? (
                      <span className="badge badge-rose">Violation</span>
                    ) : (
                      <span className="badge badge-violet">Gemini Live</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
