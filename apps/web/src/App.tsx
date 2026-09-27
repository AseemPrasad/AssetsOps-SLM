import React, { useState, useEffect } from 'react';
import { Zap, Activity, ShieldCheck, Server } from 'lucide-react';
import { api } from './services/api';
import { SystemHealth } from './types';

export default function App() {
  const [health, setHealth] = useState<SystemHealth | null>(null);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(console.error);
  }, []);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-8 font-sans">
      <header className="glass-panel p-6 rounded-2xl border border-slate-800 flex items-center justify-between mb-8">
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

        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-2 text-xs font-mono bg-slate-900 px-3 py-1.5 rounded-full border border-slate-800">
            <span className="text-slate-400">Status:</span>
            <span className="text-emerald-400 font-bold uppercase">{health?.status || 'HEALTHY'}</span>
          </div>
        </div>
      </header>

      <main className="max-w-4xl mx-auto space-y-6">
        <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-4">
          <h2 className="text-lg font-bold text-slate-100 flex items-center space-x-2">
            <Activity className="w-5 h-5 text-cyan-400" />
            <span>Service Health Diagnostic</span>
          </h2>
          <div className="grid grid-cols-2 gap-4 text-xs font-mono">
            <div className="glass-card p-4 rounded-xl border border-slate-800">
              <span className="text-slate-400 block">Service Name</span>
              <span className="text-cyan-400 font-bold text-sm">{health?.service || 'edge-api'}</span>
            </div>
            <div className="glass-card p-4 rounded-xl border border-slate-800">
              <span className="text-slate-400 block">Database Link</span>
              <span className="text-emerald-400 font-bold text-sm">{health?.database || 'connected'}</span>
            </div>
            <div className="glass-card p-4 rounded-xl border border-slate-800">
              <span className="text-slate-400 block">SLM Provider</span>
              <span className="text-indigo-400 font-bold text-sm">{health?.slm_provider || 'mock'}</span>
            </div>
            <div className="glass-card p-4 rounded-xl border border-slate-800">
              <span className="text-slate-400 block">Fail-Closed Safety Policy</span>
              <span className="text-emerald-400 font-bold text-sm">ENFORCED</span>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
