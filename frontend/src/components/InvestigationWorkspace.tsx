import React, { useState } from 'react';
import type { AssetInfo, InvestigationResponse, FeedbackSubmission } from '../types';
import { EpistemicBadge } from './EpistemicBadge';
import { FeedbackWidget } from './FeedbackWidget';
import {
  Send,
  Zap,
  RefreshCw,
  ServerOff,
  XCircle
} from 'lucide-react';

interface InvestigationWorkspaceProps {
  asset: AssetInfo;
  onExecuteQuery: (assetId: string, query: string) => Promise<InvestigationResponse>;
  onFeedbackSubmit: (feedback: FeedbackSubmission) => Promise<void>;
}

export const InvestigationWorkspace: React.FC<InvestigationWorkspaceProps> = ({
  asset,
  onExecuteQuery,
  onFeedbackSubmit
}) => {
  const [userQuery, setUserQuery] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [investigationResult, setInvestigationResult] = useState<InvestigationResponse | null>(null);

  const QUICK_QUERIES = [
    'What changed?',
    'Has this happened before?',
    'Show recent maintenance.',
    'Compare with baseline.',
    'Are nearby assets abnormal?'
  ];

  const handleQuerySubmit = async (queryText: string) => {
    if (!queryText.trim()) return;
    setUserQuery(queryText);
    setLoading(true);
    setError(null);

    try {
      const result = await onExecuteQuery(asset.asset_id, queryText);
      setInvestigationResult(result);
    } catch (err: any) {
      setError(err.message || 'Failed to execute investigation query.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* 1. Header & Asset Identity Box */}
      <div className="card" style={{ padding: '1rem', borderLeft: '4px solid var(--accent-blue)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              OPERATIONAL INVESTIGATION WORKSPACE
            </div>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: '0.15rem 0' }}>
              Asset: {asset.name} ({asset.asset_id})
            </h2>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
              Zone: {asset.zone_id} | Type: {asset.asset_type}
            </div>
          </div>
          {investigationResult && (
            <div style={{ textAlign: 'right', fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', justifyContent: 'flex-end' }}>
                {investigationResult.fallback ? (
                  <span style={{ color: 'var(--accent-amber)', display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
                    <ServerOff size={14} /> FALLBACK MODE
                  </span>
                ) : (
                  <span style={{ color: 'var(--accent-emerald)', display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
                    <Zap size={14} /> ACTIVE SLM ENGINE
                  </span>
                )}
              </div>
              <div style={{ color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                MODEL: {investigationResult.model_version} | LATENCY: {investigationResult.latency_ms}ms
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 2. Current Anomaly Telemetry Summary Box (Observed Telemetry) */}
      <div className="card" style={{ padding: '1rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
          <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>
            CURRENT ANOMALY TELEMETRY SUMMARY
          </span>
          <EpistemicBadge category="OBSERVED" label="LIVE TELEMETRY SNAPSHOT" />
        </div>

        <div className="telemetry-grid">
          {Object.entries(asset.latest_telemetry).map(([metric, data]) => (
            <div key={metric} className="metric-card">
              <div className="metric-label">{metric.replace('_', ' ')}</div>
              <div className="metric-value">
                {data.value} <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>{data.unit}</span>
              </div>
              <div className={`metric-delta ${data.delta_pct > 0 ? 'delta-up' : data.delta_pct < 0 ? 'delta-down' : 'delta-neutral'}`}>
                {data.delta_pct > 0 ? `+${data.delta_pct}%` : `${data.delta_pct}%`}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 3. Investigation Evidence & SLM Response Panel */}
      <div className="card" style={{ padding: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>
            INVESTIGATION EVIDENCE & SYNTHESIS
          </h3>
          {investigationResult ? (
            <EpistemicBadge category={investigationResult.fallback ? 'DERIVED' : 'HYPOTHESIS'} label={investigationResult.fallback ? 'DETERMINISTIC EVIDENCE' : 'SLM HYPOTHESIS'} />
          ) : (
            <EpistemicBadge category="UNAVAILABLE" label="AWAITING QUERY" />
          )}
        </div>

        {/* Quick Query Pills */}
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
          {QUICK_QUERIES.map((q) => (
            <button key={q} className="query-pill" onClick={() => handleQuerySubmit(q)} disabled={loading}>
              {q}
            </button>
          ))}
        </div>

        {/* Input Query Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleQuerySubmit(userQuery);
          }}
          style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.25rem' }}
        >
          <input
            type="text"
            value={userQuery}
            onChange={(e) => setUserQuery(e.target.value)}
            placeholder="Ask investigation question (e.g. Compare vibration with baseline)..."
            style={{
              flex: 1,
              backgroundColor: 'var(--bg-input)',
              color: 'var(--text-primary)',
              border: '1px solid var(--border-color)',
              borderRadius: '4px',
              padding: '0.6rem 0.85rem',
              fontSize: '0.88rem',
              fontFamily: 'var(--font-sans)'
            }}
          />
          <button type="submit" className="btn btn-primary" disabled={loading || !userQuery.trim()}>
            {loading ? <RefreshCw className="spin" size={16} /> : <Send size={16} />}
            Investigate
          </button>
        </form>

        {/* Loading / Error States */}
        {loading && (
          <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            <RefreshCw size={24} className="spin" style={{ marginBottom: '0.5rem' }} />
            <div>Executing Tool Pipeline & Synthesizing SEO Evidence...</div>
          </div>
        )}

        {error && (
          <div style={{ padding: '1rem', backgroundColor: 'rgba(244, 63, 94, 0.1)', border: '1px solid var(--accent-rose)', borderRadius: '4px', color: 'var(--accent-rose)', marginBottom: '1rem' }}>
            <XCircle size={18} style={{ verticalAlign: 'middle', marginRight: '0.5rem' }} />
            {error}
          </div>
        )}

        {/* SLM Response Body */}
        {investigationResult && !loading && (
          <div>
            {/* Explicit Classification Bar */}
            <div style={{
              backgroundColor: 'var(--bg-secondary)',
              padding: '0.85rem 1rem',
              borderRadius: '4px',
              border: '1px solid var(--border-color)',
              marginBottom: '1rem',
              fontFamily: 'var(--font-sans)'
            }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', marginBottom: '0.4rem', display: 'flex', gap: '0.75rem' }}>
                <span style={{ color: 'var(--badge-observed-text)' }}>[OBSERVED: Direct Telemetry]</span>
                <span style={{ color: 'var(--badge-derived-text)' }}>[DERIVED: Baselines & Z-Scores]</span>
                <span style={{ color: 'var(--badge-hypothesis-text)' }}>[HYPOTHESIS: SLM Reasoning]</span>
              </div>
              <div style={{ fontSize: '0.92rem', whiteSpace: 'pre-wrap', lineHeight: 1.6, color: 'var(--text-primary)' }}>
                {investigationResult.response}
              </div>
            </div>

            {/* Tool & Evidence References */}
            <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '0.85rem' }}>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', marginBottom: '0.5rem' }}>
                EXECUTED TOOL TRACES & EVIDENTIAL REFERENCES
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {investigationResult.tool_calls.length > 0 ? (
                  investigationResult.tool_calls.map((tc, idx) => (
                    <div key={idx} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.8rem', padding: '0.4rem 0.6rem', backgroundColor: 'var(--bg-secondary)', borderRadius: '4px', fontFamily: 'var(--font-mono)' }}>
                      <span style={{ color: 'var(--accent-cyan)' }}>
                        tool: {tc.tool_name}({JSON.stringify(tc.tool_args)})
                      </span>
                      <span style={{ color: tc.status === 'SUCCESS' ? 'var(--accent-emerald)' : 'var(--accent-rose)', fontWeight: 600 }}>
                        {tc.status}
                      </span>
                    </div>
                  ))
                ) : (
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                    No dynamic tools invoked for this query (Direct evidence synthesis).
                  </div>
                )}
              </div>
            </div>

            {/* Feedback Widget Integration */}
            <FeedbackWidget investigationId={investigationResult.investigation_id} onSubmit={onFeedbackSubmit} />
          </div>
        )}
      </div>
    </div>
  );
};
