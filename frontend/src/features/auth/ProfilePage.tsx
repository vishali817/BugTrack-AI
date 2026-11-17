/**
 * User Profile Page for BugTrack AI (Integrated with Design System).
 */

import React, { useState } from 'react';
import { Mail, Calendar, FolderGit2, LogOut } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { formatDate } from '../../utils/formatters';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Input } from '../../components/common/Input';
import { Button } from '../../components/common/Button';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { Badge } from '../../components/common/Badge';

export const ProfilePage: React.FC = () => {
  const { user, updateProfile, logout } = useAuth();

  const [firstName, setFirstName] = useState(user?.first_name || '');
  const [lastName, setLastName] = useState(user?.last_name || '');
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '');
  const [isSaving, setIsSaving] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccessMessage(null);
    setErrorMessage(null);
    setIsSaving(true);

    try {
      await updateProfile({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        avatar_url: avatarUrl.trim() || null,
      });
      setSuccessMessage('Your profile has been updated successfully.');
    } catch (err: unknown) {
      if (err instanceof Error) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage('Failed to update profile.');
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleLogout = async () => {
    setIsLoggingOut(true);
    try {
      await logout();
    } finally {
      setIsLoggingOut(false);
    }
  };

  const userInitials = (user?.full_name || user?.username || 'U')
    .split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Top Banner Card */}
      <Card>
        <CardContent className="p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 rounded-2xl bg-indigo-600 text-white text-xl font-bold flex items-center justify-center shadow-md overflow-hidden ring-4 ring-indigo-50">
                {user?.avatar_url ? (
                  <img src={user.avatar_url} alt={user.full_name} className="w-full h-full object-cover" />
                ) : (
                  <span>{userInitials}</span>
                )}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-xl font-bold text-slate-900 tracking-tight">
                    {user?.full_name || user?.username}
                  </h1>
                  <Badge variant="success" withDot>Active</Badge>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">@{user?.username}</p>
              </div>
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={handleLogout}
              isLoading={isLoggingOut}
              leftIcon={<LogOut className="w-3.5 h-3.5" />}
              className="text-red-600 hover:text-red-700 hover:bg-red-50 border-slate-200"
            >
              Sign out
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Notifications */}
      {successMessage && (
        <ErrorAlert variant="success" onDismiss={() => setSuccessMessage(null)}>
          {successMessage}
        </ErrorAlert>
      )}
      {errorMessage && (
        <ErrorAlert variant="error" onDismiss={() => setErrorMessage(null)}>
          {errorMessage}
        </ErrorAlert>
      )}

      {/* Account Info Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <CardContent className="p-5 flex items-center gap-3.5">
            <div className="p-3 bg-slate-100 rounded-xl text-indigo-600">
              <Mail className="w-5 h-5" />
            </div>
            <div className="overflow-hidden">
              <div className="text-xs font-medium text-slate-400">Email Address</div>
              <div className="text-sm font-semibold text-slate-900 truncate mt-0.5">{user?.email}</div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center gap-3.5">
            <div className="p-3 bg-slate-100 rounded-xl text-indigo-600">
              <Calendar className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-400">Member Since</div>
              <div className="text-sm font-semibold text-slate-900 mt-0.5">{formatDate(user?.date_joined)}</div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center gap-3.5">
            <div className="p-3 bg-slate-100 rounded-xl text-indigo-600">
              <FolderGit2 className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-400">Projects</div>
              <div className="text-sm font-semibold text-slate-900 mt-0.5">{user?.projects_count || 0} active</div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Edit Profile Card */}
      <Card>
        <CardHeader>
          <CardTitle>Personal Details</CardTitle>
          <CardDescription>Update your personal information and avatar</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="First Name"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                disabled={isSaving}
              />
              <Input
                label="Last Name"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                disabled={isSaving}
              />
            </div>

            <Input
              label="Avatar Image URL"
              type="url"
              value={avatarUrl}
              onChange={(e) => setAvatarUrl(e.target.value)}
              placeholder="https://example.com/avatar.jpg"
              helperText="Direct image link (JPEG, PNG, WEBP)"
              disabled={isSaving}
            />

            <div className="pt-2 flex justify-end">
              <Button type="submit" isLoading={isSaving}>
                Save Changes
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
};
