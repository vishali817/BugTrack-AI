/**
 * Application Routes Configuration for BugTrack AI.
 */

import React from 'react';
import { Routes, Route, Navigate, Link } from 'react-router-dom';
import { LoginPage } from '../features/auth/LoginPage';
import { RegisterPage } from '../features/auth/RegisterPage';
import { ProfilePage } from '../features/auth/ProfilePage';
import { ProtectedRoute } from './ProtectedRoute';
import { useAuth } from '../hooks/useAuth';
import { FolderGit2, User, LogOut, CheckCircle2, ArrowRight } from 'lucide-react';

/**
 * Temporary projects landing card for Milestone 6.2 validation.
 * Full project management UI will be constructed in Milestone 6.4.
 */
const ProjectsLandingPlaceholder: React.FC = () => {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-center items-center p-6">
      <div className="max-w-md w-full bg-slate-900/80 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl backdrop-blur">
        <div className="p-3 bg-indigo-600 rounded-xl w-fit mb-5 shadow-lg shadow-indigo-600/30">
          <FolderGit2 className="w-6 h-6 text-white" />
        </div>

        <h1 className="text-xl font-bold text-white mb-1">
          Welcome, {user?.first_name || user?.username}!
        </h1>
        <p className="text-xs text-slate-400 mb-6">
          Phase 6.2 Authentication and Session Restoration verified successfully.
        </p>

        <div className="space-y-3 mb-6">
          <div className="p-3 bg-slate-950/60 border border-slate-800 rounded-xl text-xs text-slate-300 flex items-center justify-between">
            <span className="text-slate-400">Authenticated as:</span>
            <span className="font-mono text-indigo-400">{user?.email}</span>
          </div>

          <div className="p-3 bg-slate-950/60 border border-slate-800 rounded-xl text-xs text-slate-300 flex items-center justify-between">
            <span className="text-slate-400">Security Mode:</span>
            <span className="text-emerald-400 flex items-center gap-1">
              <CheckCircle2 className="w-3.5 h-3.5" /> In-Memory JWT
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-2.5">
          <Link
            to="/profile"
            className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-xl transition-all flex items-center justify-center gap-2"
          >
            <User className="w-3.5 h-3.5" />
            <span>Manage User Profile</span>
            <ArrowRight className="w-3.5 h-3.5 ml-auto" />
          </Link>

          <button
            onClick={() => logout()}
            className="w-full py-2.5 px-4 bg-slate-950 hover:bg-red-500/10 border border-slate-800 hover:border-red-500/30 text-slate-300 hover:text-red-400 text-xs font-medium rounded-xl transition-all flex items-center justify-center gap-2"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Sign Out</span>
          </button>
        </div>
      </div>
    </div>
  );
};

export const AppRoutes: React.FC = () => {
  return (
    <Routes>
      {/* Public Authentication Routes */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Protected Routes */}
      <Route element={<ProtectedRoute />}>
        <Route path="/projects" element={<ProjectsLandingPlaceholder />} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>

      {/* Default Fallback Redirects */}
      <Route path="/" element={<Navigate to="/projects" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};
