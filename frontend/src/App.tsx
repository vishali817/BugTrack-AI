import React from 'react';
import { Bug, CheckCircle2, ShieldCheck, Sparkles } from 'lucide-react';

export const App: React.FC = () => {
  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col items-center justify-center p-6">
      <div className="max-w-2xl w-full bg-slate-800/80 backdrop-blur border border-slate-700 rounded-2xl p-8 shadow-2xl">
        <div className="flex items-center space-x-3 mb-6">
          <div className="p-3 bg-indigo-600 rounded-xl shadow-lg shadow-indigo-500/30">
            <Bug className="w-8 h-8 text-white" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
              BugTrack AI <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">v1.0 Foundation</span>
            </h1>
            <p className="text-sm text-slate-400">AI-Powered Full-Stack Issue and Bug Tracking Platform</p>
          </div>
        </div>

        <div className="bg-slate-900/60 rounded-xl p-5 border border-slate-700/60 mb-6">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Phase 1 Setup Verified
          </h2>
          <ul className="space-y-2 text-sm text-slate-300">
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400"></span>
              Backend: Django 5.x + DRF Modular Monolith configured
            </li>
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400"></span>
              Database: PostgreSQL 16 container configuration ready
            </li>
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400"></span>
              Frontend: Vite + React 18 + TypeScript + Tailwind CSS initialized
            </li>
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400"></span>
              Security: CSRF & Refresh Cookie token workflow architecture aligned
            </li>
          </ul>
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs text-slate-400">
          <div className="p-3 rounded-lg bg-slate-800 border border-slate-700 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-indigo-400" />
            <span>Strict Project-Level RBAC</span>
          </div>
          <div className="p-3 rounded-lg bg-slate-800 border border-slate-700 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-purple-400" />
            <span>AI Classification & Similarity</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default App;
