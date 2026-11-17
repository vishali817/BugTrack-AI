/**
 * Authentication Layout for Login, Registration, and Recovery views.
 */

import React, { ReactNode } from 'react';
import { Bug, ShieldCheck } from 'lucide-react';

interface AuthLayoutProps {
  children: ReactNode;
  title: string;
  subtitle: string;
}

export const AuthLayout: React.FC<AuthLayoutProps> = ({ children, title, subtitle }) => {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-center items-center p-4 sm:p-6 lg:p-8">
      {/* Background glow effects */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -left-40 w-96 h-96 bg-indigo-600/10 rounded-full blur-3xl"></div>
        <div className="absolute -bottom-40 -right-40 w-96 h-96 bg-blue-600/10 rounded-full blur-3xl"></div>
      </div>

      <div className="relative w-full max-w-md">
        {/* Brand Header */}
        <div className="flex flex-col items-center mb-8 text-center">
          <div className="p-3 bg-gradient-to-tr from-indigo-600 to-indigo-500 rounded-2xl shadow-xl shadow-indigo-600/20 mb-4 ring-1 ring-white/10">
            <Bug className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            BugTrack <span className="text-indigo-400">AI</span>
          </h1>
          <p className="text-xs uppercase tracking-widest text-slate-400 font-medium mt-1">
            Enterprise Issue Tracking
          </p>
        </div>

        {/* Auth Card */}
        <div className="bg-slate-900/80 backdrop-blur-xl border border-slate-800 rounded-2xl shadow-2xl p-6 sm:p-8">
          <div className="mb-6">
            <h2 className="text-xl font-semibold text-white tracking-tight">{title}</h2>
            <p className="text-sm text-slate-400 mt-1">{subtitle}</p>
          </div>

          {children}
        </div>

        {/* Security & System Footer */}
        <div className="mt-8 text-center text-xs text-slate-500 flex flex-col items-center gap-2">
          <div className="flex items-center gap-1.5 text-slate-400">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Secure In-Memory JWT & HTTP-Only Cookie Session</span>
          </div>
          <p>&copy; {new Date().getFullYear()} BugTrack AI. All rights reserved.</p>
        </div>
      </div>
    </div>
  );
};
