/**
 * Application Routes Configuration for BugTrack AI.
 */

import React from 'react';
import { Routes, Route, Navigate, Link, Outlet } from 'react-router-dom';
import { LoginPage } from '../features/auth/LoginPage';
import { RegisterPage } from '../features/auth/RegisterPage';
import { ProfilePage } from '../features/auth/ProfilePage';
import { ProtectedRoute } from './ProtectedRoute';
import { AppLayout } from '../layouts/AppLayout';
import { useAuth } from '../hooks/useAuth';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { Badge } from '../components/common/Badge';
import { FolderGit2, ArrowRight, ShieldCheck, CheckCircle2 } from 'lucide-react';

/**
 * Projects landing view for Milestone 6.3 validation.
 * Full project management UI will be constructed in Milestone 6.4.
 */
const ProjectsLandingView: React.FC = () => {
  const { user } = useAuth();

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Welcome back, {user?.first_name || user?.username}!
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          BugTrack AI SaaS Dashboard and Application Layout initialized.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <Card className="border-indigo-100 bg-gradient-to-br from-white to-indigo-50/30">
          <CardHeader>
            <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center mb-2 shadow-sm">
              <FolderGit2 className="w-5 h-5" />
            </div>
            <CardTitle>Projects & Issues</CardTitle>
            <CardDescription>
              Collaborate on issues, track progress, and inspect project health.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-2.5 text-xs text-slate-600 mb-5">
              <div className="flex items-center justify-between p-2.5 rounded-lg bg-white border border-slate-200/80">
                <span className="text-slate-500">Active Account:</span>
                <span className="font-semibold text-slate-900">{user?.email}</span>
              </div>
              <div className="flex items-center justify-between p-2.5 rounded-lg bg-white border border-slate-200/80">
                <span className="text-slate-500">Membership Count:</span>
                <Badge variant="primary">{user?.projects_count || 0} Projects</Badge>
              </div>
            </div>
            <Link to="/profile">
              <Button variant="outline" size="sm" className="w-full">
                <span>View Account Settings</span>
                <ArrowRight className="w-3.5 h-3.5 ml-auto" />
              </Button>
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center mb-2 shadow-sm">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <CardTitle>Session & Security Status</CardTitle>
            <CardDescription>
              Verified Phase 6.1 and 6.2 security guarantees.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-xs text-slate-600">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                <span>In-Memory Access Token (Zero localStorage footprint)</span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                <span>HTTP-Only Refresh Cookie with CSRF protection</span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                <span>Responsive Light Theme SaaS Layout verified</span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                <span>Single-promise 401 refresh concurrency control</span>
              </li>
            </ul>
          </CardContent>
        </Card>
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

      {/* Protected Routes wrapped in AppLayout */}
      <Route
        element={
          <ProtectedRoute>
            <AppLayout>
              <Outlet />
            </AppLayout>
          </ProtectedRoute>
        }
      >
        <Route path="/projects" element={<ProjectsLandingView />} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>

      {/* Default Fallback Redirects */}
      <Route path="/" element={<Navigate to="/projects" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};
