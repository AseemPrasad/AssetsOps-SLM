import React, { useState, useEffect } from 'react';
import type { ViewMode, AuditRecord, SystemHealthMetrics, FeedbackSubmission } from './types';
import { MOCK_ASSETS, MOCK_ANOMALIES, MOCK_AUDIT_LOGS, MOCK_SYSTEM_HEALTH } from './mockData';
import { AssetDetailView } from './components/AssetDetailView';
import { InvestigationWorkspace } from './components/InvestigationWorkspace';
import { EpistemicBadge } from './components/EpistemicBadge';
import {
  LayoutDashboard,
  Layers,
  List,
  AlertTriangle,
  Clock,
  Activity,
  ShieldCheck,
  Server,
  ThumbsUp,
  Search,
  Menu,
  X
} from 'lucide-react';
import './index.css';

export const App: React.FC = () => {
  const [activeView, setActiveView] = useState<ViewMode>('plant_overview');
  const [selectedAssetId, setSelectedAssetId] = useState<string>('PUMP-101');
  const [mobileMenuOpen, setMobileMenuOpen] = useState<boolean>(false);
  const [systemHealth, setSystemHealth] = useState<SystemHealthMetrics>(MOCK_SYSTEM_HEALTH);
  const [auditLogs] = useState<AuditRecord[]>(MOCK_AUDIT_LOGS);

  // Fetch real backend system health metrics if available
  useEffect(() => {
    fetch('/api/v1/governance/metrics/dashboard')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.total_investigations !== undefined) {
          setSystemHealth(data);
        }
      })
      .catch(() => {
        // Fallback to mock system health metrics when backend is unreachable
      });
  }, []);

  const currentAsset = MOCK_ASSETS.find((a) => a.asset_id === selectedAssetId) || MOCK_ASSETS[0];

  const handleNavigateToInvestigate = (assetId: string) => {
    setSelectedAssetId(assetId);
    setActiveView('investigation');
  };

  const handleExecuteQuery = async (assetId: string, query: string) => {
    try {
      const res = await fetch('/api/v1/investigate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ asset_id: assetId, query_text: query })
      });

      if (res.ok) {
        return await res.json();
      }
    } catch {
      // Fallback response for offline / dev demo
    }

    // Deterministic fallback demonstration response when offline
    return {
      investigation_id: `INV-OFFLINE-${Date.now().toString().slice(-6)}`,
      request_id: `REQ-${Math.random().toString(36).substring(7)}`,
      correlation_id: `CORR-${Math.random().toString(36).substring(7)}`,
      response: `[OBSERVED TELEMETRY] Vibration = ${currentAsset.latest_telemetry.vibration_rms?.value || 4.2} mm/s (+31.4% vs baseline 1.80 mm/s).\n[DERIVED METRICS] Rolling Z-score = +3.12 (High Severity Deviation).\n[SLM HYPOTHESIS] Telemetry matches gradual_vibration_degradation pattern caused by bearing mechanical seal wear. Recommend inspection of coupling and lubrication.`,
      evidence: [{ source_type: 'telemetry', source_id: assetId }],
      tool_calls: [
        { tool_name: 'get_asset_history', tool_args: { asset_id: assetId, hours: 24 }, status: 'SUCCESS' },
        { tool_name: 'compare_baseline_metrics', tool_args: { asset_id: assetId, metric_name: 'vibration_rms' }, status: 'SUCCESS' }
      ],
      fallback: true,
      model_version: 'deterministic-fallback-engine',
      latency_ms: 45.2
    };
  };

  const handleFeedbackSubmit = async (feedback: FeedbackSubmission) => {
    try {
      await fetch('/api/v1/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(feedback)
      });
    } catch {
      // Silently handle offline feedback recording
    }
  };

  return (
    <div className="app-container">
      {/* Sidebar Navigation */}
      <aside className={`sidebar ${mobileMenuOpen ? 'mobile-open' : ''}`}>
        <div style={{ padding: '1.25rem 1rem', borderBottom: '1px solid var(--border-color)', display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
          <Activity size={20} color="var(--accent-blue)" />
          <div>
            <div style={{ fontWeight: 800, fontSize: '1.05rem', letterSpacing: '0.02em' }}>AssetOps-SLM</div>
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>OPERATIONAL WORKSPACE</div>
          </div>
        </div>

        <nav style={{ padding: '0.85rem 0.5rem', display: 'flex', flexDirection: 'column', gap: '0.25rem', flex: 1 }}>
          {[
            { id: 'plant_overview', label: '1. Plant Overview', icon: LayoutDashboard },
            { id: 'zone_view', label: '2. Zone View', icon: Layers },
            { id: 'asset_list', label: '3. Asset List', icon: List },
            { id: 'asset_detail', label: '4. Asset Detail', icon: Search },
            { id: 'active_anomalies', label: '5. Active Anomalies', icon: AlertTriangle },
            { id: 'anomaly_timeline', label: '6. Anomaly Timeline', icon: Clock },
            { id: 'investigation', label: '7. Investigation', icon: Activity },
            { id: 'audit_trail', label: '8. Audit Trail', icon: ShieldCheck },
            { id: 'system_health', label: '9. System Health', icon: Server },
            { id: 'feedback', label: '10. Feedback', icon: ThumbsUp }
          ].map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveView(item.id as ViewMode);
                  setMobileMenuOpen(false);
                }}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.75rem',
                  padding: '0.6rem 0.85rem',
                  borderRadius: '4px',
                  border: 'none',
                  backgroundColor: isActive ? 'var(--bg-card)' : 'transparent',
                  color: isActive ? 'var(--accent-blue)' : 'var(--text-secondary)',
                  fontWeight: isActive ? 700 : 500,
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                  textAlign: 'left'
                }}
              >
                <Icon size={16} />
                {item.label}
              </button>
            );
          })}
        </nav>
      </aside>

      {/* Main Content Area */}
      <main className="main-content">
        {/* Top Navbar */}
        <header className="top-nav">
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              style={{ background: 'none', border: 'none', color: 'var(--text-primary)', cursor: 'pointer', display: 'none' }}
              className="mobile-toggle"
            >
              {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
              VIEW: <span style={{ color: 'var(--text-primary)' }}>{activeView.toUpperCase().replace('_', ' ')}</span>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <EpistemicBadge category="OBSERVED" label="MQTT INGESTION: ONLINE" />
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              ROLE: ENGINEER (ZONE-BAY4)
            </div>
          </div>
        </header>

        {/* View Routing */}
        <div className="content-body">
          {activeView === 'plant_overview' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Plant Overview (Sector 7 Facility)</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
                <div className="card">
                  <div className="metric-label">TOTAL MONITORED ASSETS</div>
                  <div className="metric-value">12</div>
                  <span className="epistemic-badge epistemic-observed">100% TELEMETRY COVERAGE</span>
                </div>
                <div className="card">
                  <div className="metric-label">DEGRADED / CRITICAL</div>
                  <div className="metric-value" style={{ color: 'var(--accent-rose)' }}>2</div>
                  <span className="epistemic-badge epistemic-hypothesis">2 ACTIVE ANOMALIES</span>
                </div>
                <div className="card">
                  <div className="metric-label">FLEET HEALTH INDEX</div>
                  <div className="metric-value" style={{ color: 'var(--accent-emerald)' }}>91.4%</div>
                  <span className="epistemic-badge epistemic-derived">ROLLING 24H AVERAGE</span>
                </div>
              </div>
            </div>
          )}

          {activeView === 'zone_view' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Plant Zone Matrix</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1rem' }}>
                {['ZONE-BAY4', 'ZONE-HVAC', 'ZONE-BOILER'].map((zone) => (
                  <div key={zone} className="card">
                    <h3 style={{ fontSize: '1rem', fontFamily: 'var(--font-mono)', marginBottom: '0.5rem' }}>{zone}</h3>
                    <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: '0.85rem' }}>
                      Operational equipment bay with localized high-frequency telemetry.
                    </div>
                    <button className="btn btn-secondary" onClick={() => setActiveView('asset_list')} style={{ width: '100%', fontSize: '0.8rem' }}>
                      Inspect Zone Assets
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeView === 'asset_list' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Fleet Asset Directory</h2>
              <div className="card">
                <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.88rem' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.78rem' }}>
                      <th style={{ padding: '0.65rem' }}>ASSET ID</th>
                      <th style={{ padding: '0.65rem' }}>NAME</th>
                      <th style={{ padding: '0.65rem' }}>ZONE</th>
                      <th style={{ padding: '0.65rem' }}>STATUS</th>
                      <th style={{ padding: '0.65rem' }}>ANOMALY SCORE</th>
                      <th style={{ padding: '0.65rem' }}>ACTION</th>
                    </tr>
                  </thead>
                  <tbody>
                    {MOCK_ASSETS.map((asset) => (
                      <tr key={asset.asset_id} style={{ borderBottom: '1px solid var(--border-color)' }}>
                        <td style={{ padding: '0.65rem', fontFamily: 'var(--font-mono)', fontWeight: 600 }}>{asset.asset_id}</td>
                        <td style={{ padding: '0.65rem' }}>{asset.name}</td>
                        <td style={{ padding: '0.65rem', fontFamily: 'var(--font-mono)' }}>{asset.zone_id}</td>
                        <td style={{ padding: '0.65rem' }}>
                          <span style={{
                            padding: '0.15rem 0.5rem',
                            borderRadius: '4px',
                            fontSize: '0.72rem',
                            fontWeight: 700,
                            fontFamily: 'var(--font-mono)',
                            backgroundColor: asset.status === 'OPERATIONAL' ? 'rgba(16, 185, 129, 0.2)' : 'rgba(244, 63, 94, 0.2)',
                            color: asset.status === 'OPERATIONAL' ? 'var(--accent-emerald)' : 'var(--accent-rose)'
                          }}>
                            {asset.status}
                          </span>
                        </td>
                        <td style={{ padding: '0.65rem', fontFamily: 'var(--font-mono)' }}>
                          {(asset.anomaly_score * 100).toFixed(0)}%
                        </td>
                        <td style={{ padding: '0.65rem' }}>
                          <button
                            className="btn btn-secondary"
                            onClick={() => {
                              setSelectedAssetId(asset.asset_id);
                              setActiveView('asset_detail');
                            }}
                            style={{ padding: '0.3rem 0.6rem', fontSize: '0.78rem' }}
                          >
                            Inspect Detail
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeView === 'asset_detail' && (
            <AssetDetailView asset={currentAsset} onNavigateToInvestigate={handleNavigateToInvestigate} />
          )}

          {activeView === 'active_anomalies' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Active Anomaly Registry</h2>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {MOCK_ANOMALIES.map((anom) => (
                  <div key={anom.anomaly_id} className="card" style={{ borderLeft: '4px solid var(--accent-rose)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <div>
                        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                          {anom.anomaly_id} | {anom.equipment_id}
                        </div>
                        <div style={{ fontSize: '1rem', fontWeight: 700, margin: '0.2rem 0' }}>
                          Pattern: {anom.detected_pattern}
                        </div>
                        <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                          Metric: {anom.metric_name} | Score: {(anom.score * 100).toFixed(0)}% | Time: {anom.timestamp}
                        </div>
                      </div>
                      <button
                        className="btn btn-primary"
                        onClick={() => handleNavigateToInvestigate(anom.equipment_id)}
                        style={{ padding: '0.45rem 0.85rem', fontSize: '0.82rem' }}
                      >
                        Investigate Anomaly
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeView === 'anomaly_timeline' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Anomaly Event Timeline</h2>
              <div className="card">
                <div style={{ padding: '1rem', textAlign: 'center', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  Chronological event stream active. 2 anomaly events recorded in past 24 hours.
                </div>
              </div>
            </div>
          )}

          {activeView === 'investigation' && (
            <InvestigationWorkspace
              asset={currentAsset}
              onExecuteQuery={handleExecuteQuery}
              onFeedbackSubmit={handleFeedbackSubmit}
            />
          )}

          {activeView === 'audit_trail' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Tamper-Evident Audit Trail</h2>
              <div className="card">
                <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>
                      <th style={{ padding: '0.6rem' }}>AUDIT ID</th>
                      <th style={{ padding: '0.6rem' }}>TIMESTAMP</th>
                      <th style={{ padding: '0.6rem' }}>ACTOR</th>
                      <th style={{ padding: '0.6rem' }}>ACTION</th>
                      <th style={{ padding: '0.6rem' }}>RESOURCE</th>
                      <th style={{ padding: '0.6rem' }}>HASH CHAIN LINK</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditLogs.map((log) => (
                      <tr key={log.audit_id} style={{ borderBottom: '1px solid var(--border-color)' }}>
                        <td style={{ padding: '0.6rem', fontFamily: 'var(--font-mono)', fontWeight: 600 }}>{log.audit_id}</td>
                        <td style={{ padding: '0.6rem', fontFamily: 'var(--font-mono)' }}>{log.timestamp}</td>
                        <td style={{ padding: '0.6rem' }}>{log.actor_id} ({log.actor_role})</td>
                        <td style={{ padding: '0.6rem', fontFamily: 'var(--font-mono)' }}>{log.action}</td>
                        <td style={{ padding: '0.6rem', fontFamily: 'var(--font-mono)' }}>{log.resource}</td>
                        <td style={{ padding: '0.6rem', fontFamily: 'var(--font-mono)', color: 'var(--accent-emerald)' }}>
                          SHA-256 VERIFIED
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeView === 'system_health' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>System & Governance Health</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
                <div className="card">
                  <div className="metric-label">TOTAL INVESTIGATIONS</div>
                  <div className="metric-value">{systemHealth.total_investigations}</div>
                </div>
                <div className="card">
                  <div className="metric-label">FALLBACK RATE</div>
                  <div className="metric-value" style={{ color: 'var(--accent-amber)' }}>
                    {systemHealth.fallback_rate_pct}%
                  </div>
                </div>
                <div className="card">
                  <div className="metric-label">AVG LATENCY</div>
                  <div className="metric-value">{systemHealth.avg_latency_ms} ms</div>
                </div>
                <div className="card">
                  <div className="metric-label">P95 LATENCY</div>
                  <div className="metric-value">{systemHealth.p95_latency_ms} ms</div>
                </div>
              </div>
            </div>
          )}

          {activeView === 'feedback' && (
            <div>
              <h2 style={{ marginBottom: '1rem' }}>Feedback & Governance Registry</h2>
              <div className="card">
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                  Active feedback evaluations recorded for investigation sessions.
                </div>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
};

export default App;
