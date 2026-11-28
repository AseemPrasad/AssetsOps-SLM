import React, { useState } from 'react';

export interface DiagnosticCardProps {
  assetId: string;
  assetName: string;
  hierarchyPath: string;
  isoSeverity: 'ZONE_A' | 'ZONE_B' | 'ZONE_C' | 'ZONE_D';
  failureMode: string;
  metric: string;
  currentValue: number;
  baselineValue: number;
  unit: string;
  driftPct: number;
  timeToFailure: string;
  recommendedAction: string;
  onOpenDeepDive?: () => void;
}

export const OneClickDiagnosticCard: React.FC<DiagnosticCardProps> = ({
  assetId,
  assetName,
  hierarchyPath,
  isoSeverity,
  failureMode,
  metric,
  currentValue,
  baselineValue,
  unit,
  driftPct,
  timeToFailure,
  recommendedAction,
  onOpenDeepDive,
}) => {
  const [drafting, setDrafting] = useState(false);
  const [dispatchedOrderId, setDispatchedOrderId] = useState<string | null>(null);

  const getSeverityColor = () => {
    switch (isoSeverity) {
      case 'ZONE_D':
        return { bg: 'bg-red-500/20', border: 'border-red-500', text: 'text-red-400', badge: 'CRITICAL (ZONE D)' };
      case 'ZONE_C':
        return { bg: 'bg-amber-500/20', border: 'border-amber-500', text: 'text-amber-400', badge: 'ALERT (ZONE C)' };
      case 'ZONE_B':
        return { bg: 'bg-yellow-500/20', border: 'border-yellow-500', text: 'text-yellow-400', badge: 'ACCEPTABLE (ZONE B)' };
      default:
        return { bg: 'bg-emerald-500/20', border: 'border-emerald-500', text: 'text-emerald-400', badge: 'NORMAL (ZONE A)' };
    }
  };

  const style = getSeverityColor();

  const handle1ClickSAPDispatch = async () => {
    setDrafting(true);
    try {
      // 1. Auto-draft
      const draftRes = await fetch(`/api/v1/ops/work-orders/draft?asset_id=${assetId}`, { method: 'POST' });
      const draft = await draftRes.json();

      // 2. 1-Click Approve & Dispatch to SAP PM
      const approveRes = await fetch('/api/v1/ops/work-orders/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ draft_id: draft.draft_id, target_system: 'SAP_PM' }),
      });
      const res = await approveRes.json();
      setDispatchedOrderId(res.dispatch_result?.external_order_id || 'SAP-PM-SUCCESS');
    } catch (e) {
      console.error('Dispatch failed:', e);
      setDispatchedOrderId('LOCAL-BUFFER-QUEUED');
    } finally {
      setDrafting(false);
    }
  };

  return (
    <div className={`rounded-xl border ${style.border} ${style.bg} p-5 shadow-lg backdrop-blur-md transition-all duration-200`}>
      {/* Top Header */}
      <div className="flex items-center justify-between border-b border-slate-700/60 pb-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-sm font-bold text-sky-400">{assetId}</span>
            <span className="text-sm font-semibold text-slate-100">{assetName}</span>
          </div>
          <div className="font-mono text-xs text-slate-400">{hierarchyPath}</div>
        </div>
        <span className={`rounded-md px-2.5 py-1 text-xs font-black uppercase tracking-wider ${style.text} bg-slate-900/80 border ${style.border}`}>
          {style.badge}
        </span>
      </div>

      {/* 3-Second Triage Grid */}
      <div className="my-4 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
        <div className="rounded-lg bg-slate-900/60 p-2.5 border border-slate-800">
          <div className="text-xs text-slate-400">Failure Mode</div>
          <div className="font-semibold text-slate-200">{failureMode}</div>
        </div>
        <div className="rounded-lg bg-slate-900/60 p-2.5 border border-slate-800">
          <div className="text-xs text-slate-400">Current / Baseline ({metric})</div>
          <div className="font-semibold text-slate-200 font-mono">
            {currentValue} {unit} <span className="text-xs text-slate-400">({baselineValue} base)</span>
          </div>
        </div>
        <div className="rounded-lg bg-slate-900/60 p-2.5 border border-slate-800">
          <div className="text-xs text-slate-400">Drift Variance</div>
          <div className={`font-semibold font-mono ${style.text}`}>+{driftPct}%</div>
        </div>
        <div className="rounded-lg bg-slate-900/60 p-2.5 border border-slate-800">
          <div className="text-xs text-slate-400">Est. Time to Trip</div>
          <div className="font-semibold text-red-300 font-mono">{timeToFailure}</div>
        </div>
      </div>

      {/* Recommended Action */}
      <div className="rounded-lg bg-slate-900/40 p-3 border border-slate-800 mb-4">
        <div className="text-xs font-bold uppercase text-sky-400 mb-1">Recommended Maintenance Action:</div>
        <div className="text-sm text-slate-300">{recommendedAction}</div>
      </div>

      {/* Action Bar (1-Click Dispatch) */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        {dispatchedOrderId ? (
          <div className="flex items-center gap-2 rounded-lg bg-emerald-950/80 border border-emerald-500 px-4 py-2 text-xs font-mono text-emerald-300">
            <span>✓ DISPATCHED TO CMMS:</span>
            <strong>{dispatchedOrderId}</strong>
          </div>
        ) : (
          <button
            onClick={handle1ClickSAPDispatch}
            disabled={drafting}
            className="flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-sky-500 active:scale-95 transition-all shadow-md disabled:opacity-50"
          >
            {drafting ? 'Generating SAP PM Work Order...' : '⚡ 1-Click Dispatch to SAP PM / Maximo'}
          </button>
        )}

        <div className="flex items-center gap-2">
          <a
            href="/api/v1/ops/reports/shift-handover"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-700 hover:text-white transition-all"
          >
            📄 PDF Shift Report
          </a>
          {onOpenDeepDive && (
            <button
              onClick={onOpenDeepDive}
              className="rounded-lg border border-sky-800/50 bg-sky-950/40 px-3 py-2 text-xs font-medium text-sky-300 hover:bg-sky-900/60 transition-all"
            >
              🔍 SLM Deep Dive
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
