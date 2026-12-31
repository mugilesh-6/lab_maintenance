import React, { useState } from 'react';
import { KeyRound, UserCheck } from 'lucide-react';
import { Button, Card, InputField, PageHeader, StatusBadge } from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import { humanizeEnum } from '@/utils/format';

export const ProfilePage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const toast = useToast();

  const [profile, setProfile] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
    department: user?.department || '',
    identifier_code: user?.identifier_code || '',
    specialization: user?.specialization || '',
  });
  const [passwords, setPasswords] = useState({
    current_password: '',
    new_password: '',
    confirm_password: '',
  });
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPw, setSavingPw] = useState(false);

  if (!user) return null;

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await api.put('/auth/profile', profile);
      await refreshUser();
      toast.success('Profile updated successfully.');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to update profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (passwords.new_password !== passwords.confirm_password) {
      toast.error('New password and confirm password must match.');
      return;
    }
    setSavingPw(true);
    try {
      await api.post('/auth/change-password', passwords);
      toast.success('Password changed successfully.');
      setPasswords({ current_password: '', new_password: '', confirm_password: '' });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Password change failed.');
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="Profile & Security"
        subtitle="Manage your contact details and account credentials."
      />

      <Card className="p-6">
        <div className="mb-5 flex items-center justify-between border-b border-line pb-4 dark:border-line-dark">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-primary text-lg font-bold text-gold">
              {user.full_name.charAt(0).toUpperCase()}
            </div>
            <div>
              <div className="text-base font-bold">{user.full_name}</div>
              <div className="text-xs text-ink-secondary">{user.email}</div>
            </div>
          </div>
          <StatusBadge status={user.is_active ? 'ACTIVE' : 'OFFLINE'} />
        </div>

        <form onSubmit={handleProfileSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Full Name"
              required
              value={profile.full_name}
              onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
            />
            <InputField
              label="Phone Number"
              required
              value={profile.phone}
              onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
            />
            <InputField
              label="Department"
              value={profile.department}
              onChange={(e) => setProfile({ ...profile, department: e.target.value })}
            />
            <InputField
              label="Role (Managed by Admin)"
              disabled
              value={humanizeEnum(user.role)}
            />
            <InputField
              label="Student / Staff ID"
              value={profile.identifier_code}
              onChange={(e) => setProfile({ ...profile, identifier_code: e.target.value })}
            />
            <InputField
              label="Specialization"
              value={profile.specialization}
              onChange={(e) => setProfile({ ...profile, specialization: e.target.value })}
            />
          </div>
          <Button type="submit" loading={savingProfile}>
            <UserCheck className="h-4 w-4" />
            Save Profile
          </Button>
        </form>
      </Card>

      <Card className="p-6">
        <div className="mb-4 flex items-center gap-2 text-base font-bold">
          <KeyRound className="h-5 w-5 text-gold-dark dark:text-gold" />
          Change Password
        </div>
        <form onSubmit={handlePasswordChange} className="space-y-4">
          <InputField
            label="Current Password"
            type="password"
            required
            value={passwords.current_password}
            onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="New Password"
              type="password"
              required
              placeholder="Min 8 chars, Aa1@"
              value={passwords.new_password}
              onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })}
            />
            <InputField
              label="Confirm New Password"
              type="password"
              required
              value={passwords.confirm_password}
              onChange={(e) => setPasswords({ ...passwords, confirm_password: e.target.value })}
            />
          </div>
          <Button type="submit" variant="secondary" loading={savingPw}>
            Update Password
          </Button>
        </form>
      </Card>
    </div>
  );
};
