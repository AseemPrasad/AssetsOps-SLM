import React from 'react';
import type { AssetInfo } from '../types';
import { EpistemicBadge } from './EpistemicBadge';
import { Activity, AlertTriangle, ArrowRight } from 'lucide-react';

interface AssetDetailProps {
  asset: AssetInfo;
  onNavigateToInvestigate: (assetId: string) => void;
}

export const AssetDetailView: React.FC<AssetDetailProps> = ({ asset, onNavigateToInvestigate }) => {
  return (
    <div>
      {/* Header Banner */}
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.25rem' }}>
            <h2 style={{ fontSize: '1.4rem', fontWeight: 700 }}>{asset.name}</h2>
            <span style={{
              padding: '0.2rem 0.6rem',
              borderRadius: '4px',
              fontSize: '0.75rem',
              fontWeight: 700,
              fontFamily: 'var(--font-mono)',
              backgroundColor: asset.status === 'OPERATIONAL' ? 'rgba(16, 185, 129, 0.2)' : 'rgba(244, 63, 94, 0.2)',
              color: asset.status === 'OPERATIONAL' ? 'var(--accent-emerald)' : 'var(--accent-rose)',
              border: `1px solid ${asset.status === 'OPERATIONAL' ? 'var(--accent-emerald)' : 'var(--accent-rose)'}`
            }}>
              {asset.status}
            </span>
          </div>
          <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            ID: {asset.asset_id} | TYPE: {asset.asset_type} | MFG: {asset.manufacturer || 'N/A'} | ZONE: {asset.zone_id}
          </div>
        </div>

        <button
          className="btn btn-primary"
          onClick={() => onNavigateToInvestigate(asset.asset_id)}
          style={{ padding: '0.65rem 1.25rem', fontSize: '0.9rem' }}
        >
          <Activity size={16} /> Launch Investigation Workspace <ArrowRight size={16} />
        </button>
      </div>

      {/* Anomaly & Pattern Alert */}
      {asset.anomaly_score > 0.5 && (
        <div className="card" style={{ backgroundColor: 'rgba(244, 63, 94, 0.1)', border: '1px solid var(--accent-rose)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <AlertTriangle size={24} color="var(--accent-rose)" />
            <div>
              <div style={{ fontWeight: 700, color: 'var(--accent-rose)', fontSize: '0.95rem' }}>
                ANOMALY DETECTED (Score: {(asset.anomaly_score * 100).toFixed(0)}%)
              </div>
              <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                PATTERN: {asset.detected_pattern || 'Unclassified Telemetry Deviation'}
              </div>
            </div>
          </div>
          <EpistemicBadge category="DERIVED" label="NORMALIZED DETECTOR SCORE" />
        </div>
      )}

      {/* Telemetry vs Baseline Grid */}
      <h3 style={{ fontSize: '1rem', marginBottom: '0.85rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        Live Telemetry & Baseline Boundaries
        <EpistemicBadge category="OBSERVED" label="DIRECT SENSOR READINGS" />
      </h3>
      
      <div className="telemetry-grid" style={{ marginBottom: '1.5rem' }}>
        {Object.entries(asset.latest_telemetry).map(([metric, data]) => {
          const baseline = asset.baselines[metric];
          const isDeviated = Math.abs(data.delta_pct) > 10;
          return (
            <div key={metric} className="metric-card" style={{ borderLeft: isDeviated ? '3px solid var(--accent-rose)' : '1px solid var(--border-color)' }}>
              <div className="metric-label">{metric.replace('_', ' ')}</div>
              <div className="metric-value">
                {data.value} <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{data.unit}</span>
              </div>
              <div className={`metric-delta ${data.delta_pct > 0 ? 'delta-up' : data.delta_pct < 0 ? 'delta-down' : 'delta-neutral'}`}>
                {data.delta_pct > 0 ? `+${data.delta_pct}%` : `${data.delta_pct}%`} vs baseline
              </div>
              {baseline && (
                <div style={{ marginTop: '0.5rem', fontSize: '0.72rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  Baseline: {baseline.baseline_mean} (Std: ±{baseline.baseline_std})
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Context Panels: Maintenance History & Related Assets */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem' }}>
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
            <h4 style={{ fontSize: '0.9rem', color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>
              CMMS MAINTENANCE LOGS
            </h4>
            <EpistemicBadge category="OBSERVED" label="CMMS DB" />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <div style={{ padding: '0.6rem', backgroundColor: 'var(--bg-secondary)', borderRadius: '4px', border: '1px solid var(--border-color)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                <span>2026-09-12 (15d ago)</span>
                <span>Tech_J_Doe</span>
              </div>
              <div style={{ fontSize: '0.82rem', fontWeight: 600, marginTop: '0.25rem' }}>
                Replaced mechanical seal and bearing lubrication
              </div>
            </div>
            <div style={{ padding: '0.6rem', backgroundColor: 'var(--bg-secondary)', borderRadius: '4px', border: '1px solid var(--border-color)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                <span>2026-08-13 (45d ago)</span>
                <span>Tech_A_Smith</span>
              </div>
              <div style={{ fontSize: '0.82rem', fontWeight: 600, marginTop: '0.25rem' }}>
                Vibration alignment calibration
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
            <h4 style={{ fontSize: '0.9rem', color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>
              CORRELATED BAY ASSETS ({asset.zone_id})
            </h4>
            <EpistemicBadge category="DERIVED" label="TOPOLOGY MAP" />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.6rem', backgroundColor: 'var(--bg-secondary)', borderRadius: '4px' }}>
              <div>
                <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>COMPRESSOR-01</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Discharge Gas Compressor</div>
              </div>
              <span className="epistemic-badge epistemic-observed">OPERATIONAL</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.6rem', backgroundColor: 'var(--bg-secondary)', borderRadius: '4px' }}>
              <div>
                <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>MOTOR-101B</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Synchronous Drive Motor</div>
              </div>
              <span className="epistemic-badge epistemic-observed">OPERATIONAL</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
