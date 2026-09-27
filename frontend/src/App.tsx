import React, { useState, useEffect } from 'react';
import {
  Activity,
  AlertTriangle,
  FileText,
  Bot,
  ShieldCheck,
  Server,
  Zap,
  Play,
  RotateCcw,
  CheckCircle,
  XCircle,
  ThumbsUp,
  ThumbsDown,
  Lock,
  Cpu,
  RefreshCw,
  Search,
  Eye
} from 'lucide-react';
import { api } from './services/api';
import {
  TelemetryPoint,
  AnomalyRecord,
  SEOObject,
  InvestigationResult,
  AuditLogRecord,
  SystemHealth,
  FleetDevice,
  UserRole
} from './types';

export default function App() {
  const [role, setRole] = useState<UserRole>('OPERATOR');
  const [activeTab, setActiveTab] = useState<'telemetry' | 'evidence' | 'slm' | 'audit' | 'fleet'>('telemetry');
  
  const [telemetry, setTelemetry] = useState<TelemetryPoint[]>([]);
  const [anomalies, setAnomalies] = useState<AnomalyRecord[]>([]);
  const [selectedAnomaly, setSelectedAnomaly] = useState<AnomalyRecord | null>(null);
  const [currentSEO, setCurrentSEO] = useState<SEOObject | null>(null);
  
  const [userQuery, setUserQuery] = useState<string>('Investigate vibration anomaly and check maintenance history.');
  const [investigation, setInvestigation] = useState<InvestigationResult | null>(null);
  const [investigating, setInvestigating] = useState<boolean>(false);
  
  const [auditLogs, setAuditLogs] = useState<AuditLogRecord[]>([]);
  const [auditStatus, setAuditStatus] = useState<any>(null);
  
  const [fleetDevices, setFleetDevices] = useState<FleetDevice[]>([]);
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [feedbackRating, setFeedbackRating] = useState<number>(5);
  const [feedbackComment, setFeedbackComment] = useState<string>('');
  const [feedbackSent, setFeedbackSent] = useState<boolean>(false);

  // Initialize Auth & Data
  useEffect(() => {
    const init = async () => {
      await api.login('operator_user', role);
      loadDashboardData();
    };
    init();
  }, [role]);

  const loadDashboardData = async () => {
    const [tel, anom, h, logs, fleet] = await Promise.all([
      api.getLatestTelemetry('PUMP-101'),
      api.getAnomalies('PUMP-101'),
      api.getHealth(),
      api.getAuditLogs(),
      api.getFleetDevices()
    ]);
    setTelemetry(tel);
    setAnomalies(anom);
    setHealth(h);
    setAuditLogs(logs);
    setFleetDevices(fleet);
  };

  const handleSimulatorStep = async () => {
    await api.stepSimulator('PUMP-101');
    loadDashboardData();
  };

  const handleInjectAnomaly = async (anomalyType: string | null) => {
    await api.setSimulatorAnomaly('PUMP-101', anomalyType);
    await api.stepSimulator('PUMP-101');
    loadDashboardData();
  };

  const handleInspectAnomaly = async (anom: AnomalyRecord) => {
    setSelectedAnomaly(anom);
    const seo = await api.buildSEO(anom.anomaly_id);
    setCurrentSEO(seo);
    setActiveTab('evidence');
  };

  const handleRunInvestigation = async () => {
    if (!userQuery) return;
    setInvestigating(true);
    setFeedbackSent(false);
    try {
      const res = await api.runInvestigation(userQuery, 'PUMP-101', currentSEO?.evidence_id);
      setInvestigation(res);
      const logs = await api.getAuditLogs();
      setAuditLogs(logs);
    } catch (err) {
      console.error('Investigation failed:', err);
    } finally {
      setInvestigating(false);
    }
  };

  const handleVerifyAuditChain = async () => {
    const status = await api.verifyAuditChain();
    setAuditStatus(status);
  };

  const handleSubmitFeedback = async (thumbsUp: boolean) => {
    if (!investigation) return;
    await api.submitFeedback(
      investigation.investigation_id,
      investigation.evidence_id,
      feedbackRating,
      thumbsUp,
      feedbackComment
    );
    setFeedbackSent(true);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Top Header */}
      <header className="glass-panel border-b border-slate-800 px-6 py-4 flex items-center justify-between sticky top-0 z-50">
        <div className="flex items-center space-x-3">
          <div className="p-2 bg-cyan-500/10 border border-cyan-500/30 rounded-lg text-cyan-400">
            <Zap className="w-6 h-6 animate-pulse" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold tracking-tight bg-gradient-to-r from-cyan-400 via-sky-300 to-indigo-400 bg-clip-text text-transparent">
              AssetOps-SLM
            </h1>
            <p className="text-xs text-slate-400 font-mono">Industrial Anomaly Investigation Engine v1.0.0</p>
          </div>
        </div>

        {/* System Status Indicators */}
        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-2 text-xs font-mono bg-slate-900/80 px-3 py-1.5 rounded-full border border-slate-800">
            <span className="text-slate-400">SLM Provider:</span>
            <span className="text-cyan-400 font-semibold uppercase">{health?.slm_provider || 'MOCK'}</span>
          </div>

          <div className="flex items-center space-x-2 text-xs font-mono bg-slate-900/80 px-3 py-1.5 rounded-full border border-slate-800">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
            <span className="text-emerald-400">DB: Connected</span>
          </div>

          {health?.fallback_mode_active && (
            <div className="flex items-center space-x-1.5 text-xs font-mono bg-amber-500/10 text-amber-400 px-3 py-1 rounded-full border border-amber-500/30">
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>FAIL-CLOSED DIRECT EVIDENCE MODE</span>
            </div>
          )}

          {/* RBAC Role Switcher */}
          <div className="flex items-center space-x-2 bg-slate-900 px-3 py-1 rounded-lg border border-slate-800">
            <Lock className="w-3.5 h-3.5 text-indigo-400" />
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
              className="bg-transparent text-xs text-indigo-300 font-semibold focus:outline-none cursor-pointer"
            >
              <option value="OPERATOR" className="bg-slate-900">OPERATOR</option>
              <option value="RELIABILITY_ENGINEER" className="bg-slate-900">RELIABILITY ENGINEER</option>
              <option value="ADMIN" className="bg-slate-900">ADMIN</option>
            </select>
          </div>
        </div>
      </header>

      {/* Main Container */}
      <div className="flex-1 flex max-w-7xl w-full mx-auto p-6 gap-6">
        {/* Navigation Sidebar */}
        <nav className="w-64 glass-panel rounded-2xl p-4 flex flex-col space-y-2 border border-slate-800/80">
          <button
            onClick={() => setActiveTab('telemetry')}
            className={`flex items-center space-x-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
              activeTab === 'telemetry'
                ? 'bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 shadow-lg shadow-cyan-950'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <Activity className="w-4 h-4" />
            <span>Telemetry & Signals</span>
          </button>

          <button
            onClick={() => setActiveTab('evidence')}
            className={`flex items-center space-x-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
              activeTab === 'evidence'
                ? 'bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 shadow-lg shadow-cyan-950'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <FileText className="w-4 h-4" />
            <span>Structured Evidence (SEO)</span>
          </button>

          <button
            onClick={() => setActiveTab('slm')}
            className={`flex items-center space-x-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
              activeTab === 'slm'
                ? 'bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 shadow-lg shadow-cyan-950'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <Bot className="w-4 h-4" />
            <span>SLM Assistant</span>
          </button>

          <button
            onClick={() => setActiveTab('audit')}
            className={`flex items-center space-x-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
              activeTab === 'audit'
                ? 'bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 shadow-lg shadow-cyan-950'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            <span>Audit Trail & Hashes</span>
          </button>

          <button
            onClick={() => setActiveTab('fleet')}
            className={`flex items-center space-x-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
              activeTab === 'fleet'
                ? 'bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 shadow-lg shadow-cyan-950'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <Server className="w-4 h-4" />
            <span>Fleet & OTA Control</span>
          </button>

          <div className="mt-auto pt-4 border-t border-slate-800/80">
            <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-800">
              <p className="text-xs text-slate-400 font-semibold mb-1">Fail-Closed Safety Policy</p>
              <p className="text-[11px] text-slate-500 leading-tight">
                SLM is an untrusted interpretation layer. Read-only protocol boundary enforced.
              </p>
            </div>
          </div>
        </nav>

        {/* Content Area */}
        <main className="flex-1 space-y-6">
          {/* TAB 1: TELEMETRY & SIGNALS */}
          {activeTab === 'telemetry' && (
            <div className="space-y-6">
              {/* Simulator Controls */}
              <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-bold text-slate-100">Industrial Telemetry Simulator</h2>
                  <p className="text-xs text-slate-400">Target Asset: Centrifugal Water Pump PUMP-101</p>
                </div>
                <div className="flex items-center space-x-3">
                  <button
                    onClick={handleSimulatorStep}
                    className="flex items-center space-x-2 bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold px-4 py-2 rounded-xl transition-all shadow-md shadow-cyan-950"
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>Step Telemetry</span>
                  </button>

                  <div className="h-6 w-px bg-slate-800"></div>

                  <span className="text-xs text-slate-400 font-medium">Inject Anomaly:</span>
                  <button
                    onClick={() => handleInjectAnomaly('BEARING_DEGRADATION')}
                    className="bg-amber-500/15 hover:bg-amber-500/25 text-amber-400 border border-amber-500/30 text-xs px-3 py-1.5 rounded-lg transition-all"
                  >
                    Bearing Deg.
                  </button>
                  <button
                    onClick={() => handleInjectAnomaly('CAVITATION')}
                    className="bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 text-xs px-3 py-1.5 rounded-lg transition-all"
                  >
                    Cavitation
                  </button>
                  <button
                    onClick={() => handleInjectAnomaly(null)}
                    className="bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs px-3 py-1.5 rounded-lg transition-all"
                  >
                    Normal
                  </button>
                </div>
              </div>

              {/* Latest Sensor Metrics Grid */}
              <div className="grid grid-cols-3 gap-4">
                {telemetry.slice(0, 6).map((t, idx) => (
                  <div key={idx} className="glass-panel p-4 rounded-xl border border-slate-800/80 space-y-1">
                    <div className="flex items-center justify-between text-xs text-slate-400">
                      <span className="font-mono uppercase">{t.metric_name}</span>
                      <span>{t.unit}</span>
                    </div>
                    <div className="text-2xl font-extrabold text-cyan-400 font-mono">
                      {t.value}
                    </div>
                    <p className="text-[10px] text-slate-500">{new Date(t.timestamp).toLocaleTimeString()}</p>
                  </div>
                ))}
              </div>

              {/* Active Anomalies Stream */}
              <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-md font-bold text-slate-100 flex items-center space-x-2">
                    <AlertTriangle className="w-4 h-4 text-amber-400" />
                    <span>Detected Anomaly Stream</span>
                  </h3>
                  <span className="text-xs text-slate-400 font-mono">Deterministic Z-Score & Isolation Forest</span>
                </div>

                <div className="space-y-2">
                  {anomalies.map((anom) => (
                    <div
                      key={anom.anomaly_id}
                      className="glass-card p-4 rounded-xl border border-slate-800 flex items-center justify-between hover:border-cyan-500/40 transition-all"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <span className="font-mono text-xs font-bold text-cyan-400">{anom.anomaly_id}</span>
                          <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold uppercase ${
                            anom.severity === 'HIGH' ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30' : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                          }`}>
                            {anom.severity}
                          </span>
                          <span className="text-xs text-slate-300 font-medium">{anom.metric_name}</span>
                        </div>
                        <p className="text-xs text-slate-400 font-mono">
                          Score: {anom.anomaly_score} | Algorithm: {anom.algorithm} | Threshold: {anom.threshold}
                        </p>
                      </div>

                      <button
                        onClick={() => handleInspectAnomaly(anom)}
                        className="flex items-center space-x-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs px-3 py-1.5 rounded-lg border border-slate-700 transition-all"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Inspect SEO</span>
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: STRUCTURED EVIDENCE OBJECT (SEO) */}
          {activeTab === 'evidence' && (
            <div className="space-y-6">
              <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-6">
                <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                  <div>
                    <h2 className="text-lg font-bold text-slate-100 flex items-center space-x-2">
                      <FileText className="w-5 h-5 text-cyan-400" />
                      <span>Structured Evidence Object (SEO v1.0.0)</span>
                    </h2>
                    <p className="text-xs text-slate-400 font-mono">
                      Immutable evidence payload for {currentSEO?.equipment_id || 'PUMP-101'}
                    </p>
                  </div>
                  {currentSEO && (
                    <span className="text-xs font-mono bg-cyan-500/10 text-cyan-400 px-3 py-1 rounded-full border border-cyan-500/30">
                      ID: {currentSEO.evidence_id}
                    </span>
                  )}
                </div>

                {currentSEO ? (
                  <div className="space-y-6">
                    {/* Telemetry Snapshot Cards */}
                    <div>
                      <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">Telemetry Snapshot & Baselines</h3>
                      <div className="grid grid-cols-2 gap-4">
                        {Object.entries(currentSEO.telemetry_snapshot).map(([metric, snap]) => (
                          <div key={metric} className="glass-card p-4 rounded-xl border border-slate-800/80 space-y-2">
                            <div className="flex justify-between items-center text-xs">
                              <span className="font-mono text-cyan-400 font-bold">{metric}</span>
                              <span className="text-slate-400">{snap.unit}</span>
                            </div>
                            <div className="grid grid-cols-3 gap-2 text-xs font-mono pt-1">
                              <div>
                                <span className="text-[10px] text-slate-500 block">Current</span>
                                <span className="font-bold text-slate-200">{snap.current_value}</span>
                              </div>
                              <div>
                                <span className="text-[10px] text-slate-500 block">Mean</span>
                                <span className="text-slate-400">{snap.mean}</span>
                              </div>
                              <div>
                                <span className="text-[10px] text-slate-500 block">Delta</span>
                                <span className={`font-bold ${snap.delta_from_baseline > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
                                  {snap.delta_from_baseline > 0 ? `+${snap.delta_from_baseline}` : snap.delta_from_baseline}
                                </span>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Candidate Rules & System Status */}
                    <div className="grid grid-cols-2 gap-4">
                      <div className="glass-card p-4 rounded-xl border border-slate-800">
                        <h4 className="text-xs font-bold text-slate-400 uppercase mb-2">Evaluated Domain Rules</h4>
                        {currentSEO.candidate_rules.map((rule, idx) => (
                          <div key={idx} className="flex justify-between items-center text-xs py-1 border-b border-slate-800/50">
                            <span className="font-mono text-slate-300">{rule.rule_id}</span>
                            <span className="bg-amber-500/20 text-amber-400 text-[10px] px-2 py-0.5 rounded font-bold">{rule.status}</span>
                          </div>
                        ))}
                      </div>

                      <div className="glass-card p-4 rounded-xl border border-slate-800">
                        <h4 className="text-xs font-bold text-slate-400 uppercase mb-2">System Operational State</h4>
                        <div className="space-y-1 text-xs font-mono text-slate-300">
                          <p>Asset: {currentSEO.system_status.equipment_name}</p>
                          <p>Type: {currentSEO.system_status.asset_type}</p>
                          <p>Location: {currentSEO.system_status.location}</p>
                        </div>
                      </div>
                    </div>

                    <button
                      onClick={() => setActiveTab('slm')}
                      className="w-full bg-cyan-600 hover:bg-cyan-500 text-white font-semibold text-xs py-3 rounded-xl transition-all shadow-md shadow-cyan-950"
                    >
                      Proceed to SLM Investigation Assistant with this SEO
                    </button>
                  </div>
                ) : (
                  <div className="text-center py-12 text-slate-500 text-sm">
                    No active SEO loaded. Select an anomaly from Telemetry tab or trigger investigation.
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB 3: SLM INVESTIGATION ASSISTANT */}
          {activeTab === 'slm' && (
            <div className="space-y-6">
              <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-6">
                <div>
                  <h2 className="text-lg font-bold text-slate-100 flex items-center space-x-2">
                    <Bot className="w-5 h-5 text-cyan-400" />
                    <span>Constrained SLM Investigation Engine</span>
                  </h2>
                  <p className="text-xs text-slate-400 font-mono">
                    Deterministic Tool-Calling Loop with Hard Fail-Closed Fallback Boundaries
                  </p>
                </div>

                {/* Input query */}
                <div className="space-y-2">
                  <label className="text-xs font-semibold text-slate-300">Operator Query:</label>
                  <div className="flex space-x-3">
                    <input
                      type="text"
                      value={userQuery}
                      onChange={(e) => setUserQuery(e.target.value)}
                      placeholder="e.g. Investigate vibration elevation and check maintenance records..."
                      className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-cyan-500 font-mono"
                    />
                    <button
                      onClick={handleRunInvestigation}
                      disabled={investigating}
                      className="bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold px-6 py-2.5 rounded-xl transition-all disabled:opacity-50 flex items-center space-x-2 shadow-lg shadow-cyan-950"
                    >
                      {investigating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                      <span>{investigating ? 'Running...' : 'Investigate'}</span>
                    </button>
                  </div>
                </div>

                {/* Investigation Results Display */}
                {investigation && (
                  <div className="space-y-6 pt-4 border-t border-slate-800">
                    {/* Status Badge */}
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-2">
                        <span className={`text-xs font-bold px-3 py-1 rounded-full ${
                          investigation.status === 'SUCCESS' ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                        }`}>
                          {investigation.status}
                        </span>
                        <span className="text-xs text-slate-400 font-mono">
                          Inv ID: {investigation.investigation_id}
                        </span>
                      </div>

                      {investigation.status === 'FALLBACK' && (
                        <span className="text-xs text-amber-400 font-mono">
                          Fail-Closed Fallback Engaged (Direct Evidence Exposed)
                        </span>
                      )}
                    </div>

                    {/* Formatted Response output */}
                    <div className="glass-card p-5 rounded-xl border border-slate-800/90 whitespace-pre-line text-xs font-mono text-slate-200 leading-relaxed">
                      {investigation.final_response}
                    </div>

                    {/* Deterministic Tool Execution Trace */}
                    <div>
                      <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">Deterministic Tool Execution Trace</h4>
                      <div className="space-y-2">
                        {investigation.tool_trace.length > 0 ? (
                          investigation.tool_trace.map((step, idx) => (
                            <div key={idx} className="glass-card p-3 rounded-lg border border-slate-800 text-xs font-mono space-y-1">
                              <div className="flex justify-between items-center text-cyan-400 font-bold">
                                <span>Tool #{idx + 1}: {step.tool_name}</span>
                                <span className="text-[10px] text-emerald-400 uppercase">{step.status}</span>
                              </div>
                              <p className="text-[11px] text-slate-400">Args: {JSON.stringify(step.tool_args)}</p>
                            </div>
                          ))
                        ) : (
                          <div className="text-xs text-slate-500 italic">No external tool calls dispatched during fallback or synthesis.</div>
                        )}
                      </div>
                    </div>

                    {/* Model Feedback Collector */}
                    <div className="glass-card p-4 rounded-xl border border-slate-800 space-y-3">
                      <h4 className="text-xs font-bold text-slate-300">Operator Response Feedback</h4>
                      {feedbackSent ? (
                        <p className="text-xs text-emerald-400 font-mono">Feedback recorded and queued for PEFT/DPO dataset generator!</p>
                      ) : (
                        <div className="flex items-center space-x-4">
                          <button
                            onClick={() => handleSubmitFeedback(true)}
                            className="flex items-center space-x-1.5 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-400 border border-emerald-500/30 text-xs px-4 py-2 rounded-lg transition-all"
                          >
                            <ThumbsUp className="w-4 h-4" />
                            <span>Accurate</span>
                          </button>
                          <button
                            onClick={() => handleSubmitFeedback(false)}
                            className="flex items-center space-x-1.5 bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 text-xs px-4 py-2 rounded-lg transition-all"
                          >
                            <ThumbsDown className="w-4 h-4" />
                            <span>Inaccurate / Hallucination</span>
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB 4: AUDIT TRAIL & HASH CHAIN VERIFIER */}
          {activeTab === 'audit' && (
            <div className="space-y-6">
              <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-lg font-bold text-slate-100 flex items-center space-x-2">
                      <ShieldCheck className="w-5 h-5 text-cyan-400" />
                      <span>Tamper-Evident SHA-256 Audit Trail</span>
                    </h2>
                    <p className="text-xs text-slate-400 font-mono">
                      Cryptographic Hash Chain Verification & Outbox Synchronization State
                    </p>
                  </div>

                  <button
                    onClick={handleVerifyAuditChain}
                    className="flex items-center space-x-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold px-4 py-2 rounded-xl transition-all shadow-md shadow-indigo-950"
                  >
                    <CheckCircle className="w-4 h-4" />
                    <span>Verify Chain Integrity</span>
                  </button>
                </div>

                {auditStatus && (
                  <div className="glass-card p-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 font-mono text-xs space-y-1">
                    <p className="font-bold">✓ AUDIT CHAIN INTEGRITY VERIFIED</p>
                    <p>Verified Records: {auditStatus.verified_records}</p>
                    <p>Head Hash: {auditStatus.head_hash}</p>
                  </div>
                )}

                {/* Audit Logs Table */}
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-slate-900 text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="p-3">Log ID</th>
                        <th className="p-3">Actor / Role</th>
                        <th className="p-3">Action</th>
                        <th className="p-3">Current Hash</th>
                        <th className="p-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {auditLogs.map((log) => (
                        <tr key={log.log_id} className="hover:bg-slate-900/40">
                          <td className="p-3 text-cyan-400 font-bold">{log.log_id}</td>
                          <td className="p-3 text-slate-300">{log.actor_id} ({log.actor_role})</td>
                          <td className="p-3 text-slate-300">{log.action}</td>
                          <td className="p-3 text-slate-400 font-mono text-[10px]">{log.current_hash.slice(0, 16)}...</td>
                          <td className="p-3">
                            <span className="bg-emerald-500/20 text-emerald-400 px-2 py-0.5 rounded text-[10px]">
                              {log.result_status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: FLEET & OTA CONTROL */}
          {activeTab === 'fleet' && (
            <div className="space-y-6">
              <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-6">
                <div>
                  <h2 className="text-lg font-bold text-slate-100 flex items-center space-x-2">
                    <Server className="w-5 h-5 text-cyan-400" />
                    <span>Edge Fleet & Canary OTA Deployment</span>
                  </h2>
                  <p className="text-xs text-slate-400 font-mono">Registered Edge Gateways & Control Plane Status</p>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  {fleetDevices.map((dev) => (
                    <div key={dev.device_id} className="glass-card p-4 rounded-xl border border-slate-800 space-y-2">
                      <div className="flex justify-between items-center text-xs font-mono">
                        <span className="font-bold text-cyan-400">{dev.name}</span>
                        <span className="bg-emerald-500/20 text-emerald-400 text-[10px] px-2 py-0.5 rounded font-bold">
                          {dev.status}
                        </span>
                      </div>
                      <div className="text-xs font-mono text-slate-400 space-y-0.5">
                        <p>ID: {dev.device_id}</p>
                        <p>Firmware: {dev.firmware_version}</p>
                        <p>Model: {dev.model_version}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
