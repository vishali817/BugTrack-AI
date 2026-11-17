/**
 * Registration Page for BugTrack AI.
 */

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Mail, Lock, User as UserIcon, Eye, EyeOff, Loader2, AlertCircle } from 'lucide-react';
import { AuthLayout } from '../../layouts/AuthLayout';
import { useAuth } from '../../hooks/useAuth';
import { extractFieldErrors } from '../../utils/errors';

export const RegisterPage: React.FC = () => {
  const { register, isAuthenticated, error, clearError } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [username, setUsername] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/projects', { replace: true });
    }
  }, [isAuthenticated, navigate]);

  useEffect(() => {
    return () => {
      clearError();
    };
  }, [clearError]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFieldErrors({});

    const errors: Record<string, string> = {};
    if (!email.trim()) errors.email = 'Email address is required.';
    if (!username.trim()) errors.username = 'Username is required.';
    if (!password) {
      errors.password = 'Password is required.';
    } else if (password.length < 8) {
      errors.password = 'Password must be at least 8 characters long.';
    }
    if (!passwordConfirm) {
      errors.password_confirm = 'Please confirm your password.';
    } else if (password !== passwordConfirm) {
      errors.password_confirm = 'Passwords do not match.';
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setIsSubmitting(true);
    try {
      await register({
        email: email.trim(),
        username: username.trim(),
        first_name: firstName.trim() || undefined,
        last_name: lastName.trim() || undefined,
        password,
        password_confirm: passwordConfirm,
      });
      navigate('/projects', { replace: true });
    } catch (err) {
      const extracted = extractFieldErrors(err);
      setFieldErrors(extracted);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Join your team on BugTrack AI to manage bugs and releases"
    >
      {/* Root Error Banner */}
      {error && (
        <div className="mb-5 p-3.5 bg-red-500/10 border border-red-500/30 rounded-xl text-red-300 text-xs flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
          <div className="flex-1">{error}</div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-3.5">
        {/* Email Field */}
        <div>
          <label htmlFor="reg-email" className="block text-xs font-medium text-slate-300 mb-1">
            Email Address *
          </label>
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-500">
              <Mail className="w-4 h-4" />
            </div>
            <input
              id="reg-email"
              type="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (fieldErrors.email) setFieldErrors((prev) => ({ ...prev, email: '' }));
              }}
              placeholder="name@company.com"
              autoComplete="email"
              disabled={isSubmitting}
              className={`w-full pl-9 pr-3 py-2 bg-slate-950/60 border rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none transition-colors ${
                fieldErrors.email
                  ? 'border-red-500/60 focus:border-red-400'
                  : 'border-slate-800 focus:border-indigo-500'
              }`}
            />
          </div>
          {fieldErrors.email && (
            <p className="mt-1 text-xs text-red-400">{fieldErrors.email}</p>
          )}
        </div>

        {/* Username Field */}
        <div>
          <label htmlFor="reg-username" className="block text-xs font-medium text-slate-300 mb-1">
            Username *
          </label>
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-500">
              <UserIcon className="w-4 h-4" />
            </div>
            <input
              id="reg-username"
              type="text"
              value={username}
              onChange={(e) => {
                setUsername(e.target.value);
                if (fieldErrors.username) setFieldErrors((prev) => ({ ...prev, username: '' }));
              }}
              placeholder="johndoe"
              autoComplete="username"
              disabled={isSubmitting}
              className={`w-full pl-9 pr-3 py-2 bg-slate-950/60 border rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none transition-colors ${
                fieldErrors.username
                  ? 'border-red-500/60 focus:border-red-400'
                  : 'border-slate-800 focus:border-indigo-500'
              }`}
            />
          </div>
          {fieldErrors.username && (
            <p className="mt-1 text-xs text-red-400">{fieldErrors.username}</p>
          )}
        </div>

        {/* Name Fields (First and Last name side by side) */}
        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label htmlFor="first-name" className="block text-xs font-medium text-slate-300 mb-1">
              First Name
            </label>
            <input
              id="first-name"
              type="text"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              placeholder="John"
              disabled={isSubmitting}
              className="w-full px-3 py-2 bg-slate-950/60 border border-slate-800 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-colors"
            />
          </div>
          <div>
            <label htmlFor="last-name" className="block text-xs font-medium text-slate-300 mb-1">
              Last Name
            </label>
            <input
              id="last-name"
              type="text"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              placeholder="Doe"
              disabled={isSubmitting}
              className="w-full px-3 py-2 bg-slate-950/60 border border-slate-800 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-colors"
            />
          </div>
        </div>

        {/* Password Field */}
        <div>
          <label htmlFor="reg-password" className="block text-xs font-medium text-slate-300 mb-1">
            Password (min 8 characters) *
          </label>
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-500">
              <Lock className="w-4 h-4" />
            </div>
            <input
              id="reg-password"
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password) setFieldErrors((prev) => ({ ...prev, password: '' }));
              }}
              placeholder="••••••••"
              autoComplete="new-password"
              disabled={isSubmitting}
              className={`w-full pl-9 pr-10 py-2 bg-slate-950/60 border rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none transition-colors ${
                fieldErrors.password
                  ? 'border-red-500/60 focus:border-red-400'
                  : 'border-slate-800 focus:border-indigo-500'
              }`}
            />
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-500 hover:text-slate-300 focus:outline-none"
              tabIndex={-1}
            >
              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
          {fieldErrors.password && (
            <p className="mt-1 text-xs text-red-400">{fieldErrors.password}</p>
          )}
        </div>

        {/* Confirm Password Field */}
        <div>
          <label htmlFor="reg-password-confirm" className="block text-xs font-medium text-slate-300 mb-1">
            Confirm Password *
          </label>
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-500">
              <Lock className="w-4 h-4" />
            </div>
            <input
              id="reg-password-confirm"
              type={showPassword ? 'text' : 'password'}
              value={passwordConfirm}
              onChange={(e) => {
                setPasswordConfirm(e.target.value);
                if (fieldErrors.password_confirm) {
                  setFieldErrors((prev) => ({ ...prev, password_confirm: '' }));
                }
              }}
              placeholder="••••••••"
              autoComplete="new-password"
              disabled={isSubmitting}
              className={`w-full pl-9 pr-3 py-2 bg-slate-950/60 border rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none transition-colors ${
                fieldErrors.password_confirm
                  ? 'border-red-500/60 focus:border-red-400'
                  : 'border-slate-800 focus:border-indigo-500'
              }`}
            />
          </div>
          {fieldErrors.password_confirm && (
            <p className="mt-1 text-xs text-red-400">{fieldErrors.password_confirm}</p>
          )}
        </div>

        {/* Submit Button */}
        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full mt-3 py-2.5 px-4 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium rounded-xl shadow-lg shadow-indigo-600/30 transition-all flex items-center justify-center gap-2"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Creating account...</span>
            </>
          ) : (
            <span>Create account</span>
          )}
        </button>
      </form>

      {/* Switch to Login */}
      <div className="mt-6 text-center text-xs text-slate-400">
        Already have an account?{' '}
        <Link
          to="/login"
          className="font-medium text-indigo-400 hover:text-indigo-300 transition-colors"
        >
          Sign in
        </Link>
      </div>
    </AuthLayout>
  );
};
