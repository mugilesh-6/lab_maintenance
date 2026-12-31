import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, KeyRound, ShieldAlert } from 'lucide-react';
import { BrandLogo, Button, Card, ErrorBanner, InputField, SelectField } from '@/components/ui';
import { getDashboardPathForRole, useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';

const AuthLayout: React.FC<{
  title: string;
  subtitle: string;
  children: React.ReactNode;
}> = ({ title, subtitle, children }) => (
  <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10 dark:bg-canvas-dark">
    <div className="mb-6 flex w-full max-w-md items-center justify-between">
      <Link to="/">
        <BrandLogo />
      </Link>
      <Link
        to="/"
        className="inline-flex items-center gap-1 text-xs font-semibold text-ink-secondary hover:text-emerald-primary dark:text-ink-dark-secondary dark:hover:text-gold"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Home
      </Link>
    </div>
    <Card className="w-full max-w-md p-6 sm:p-8">
      <h1 className="text-2xl font-bold tracking-tight text-ink dark:text-ink-dark">{title}</h1>
      <p className="mt-1.5 text-sm text-ink-secondary dark:text-ink-dark-secondary">{subtitle}</p>
      <div className="mt-6">{children}</div>
    </Card>
  </div>
);

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [searchParams] = useSearchParams();
  const nextPath = searchParams.get('next');

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.');
      return;
    }
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      toast.success(`Welcome back, ${user.full_name}`);
      navigate(nextPath || getDashboardPathForRole(user.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Sign in to LabPulse"
      subtitle="Access your laboratory monitoring, fault reporting, or reservation portal."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <ErrorBanner message={error} />}
        <InputField
          label="Email Address"
          type="email"
          required
          autoComplete="email"
          placeholder="you@labpulse.edu"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <InputField
          label="Password"
          type="password"
          required
          autoComplete="current-password"
          placeholder="Enter your password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <div className="flex justify-end">
          <Link
            to="/forgot-password"
            className="text-xs font-semibold text-emerald-primary hover:underline dark:text-gold"
          >
            Forgot password?
          </Link>
        </div>
        <Button type="submit" className="w-full" loading={submitting}>
          Sign In
        </Button>
      </form>

      <p className="mt-5 text-center text-xs text-ink-secondary dark:text-ink-dark-secondary">
        New student or staff member?{' '}
        <Link to="/register" className="font-semibold text-emerald-primary hover:underline dark:text-gold">
          Create an account
        </Link>
      </p>

      <div className="mt-6 rounded-xl border border-line bg-canvas p-3.5 text-xs dark:border-line-dark dark:bg-surface-elevated">
        <div className="mb-1.5 font-semibold text-ink dark:text-ink-dark">Seeded Evaluation Accounts</div>
        <div className="space-y-1 font-mono text-[11px] text-ink-secondary dark:text-ink-dark-secondary">
          <div>Admin: admin@labpulse.edu / ChangeMe@Admin123</div>
          <div>Assistant: assistant@labpulse.edu / LabUser@123</div>
          <div>Technician: tech1@labpulse.edu / LabUser@123</div>
          <div>Student: student@labpulse.edu / LabUser@123</div>
        </div>
      </div>
    </AuthLayout>
  );
};

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    role: 'STUDENT',
    department: '',
    identifier_code: '',
    password: '',
    confirm_password: '',
  });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (form.password !== form.confirm_password) {
      setError('Password and confirm password must match.');
      return;
    }
    const pwOk = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$/.test(form.password);
    if (!pwOk) {
      setError('Password must be 8+ characters with uppercase, lowercase, number, and special character.');
      return;
    }
    setSubmitting(true);
    try {
      const user = await register(form);
      toast.success('Account created successfully.');
      navigate(getDashboardPathForRole(user.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Public administrator registration is restricted by campus security policy."
    >
      <form onSubmit={handleSubmit} className="space-y-3.5">
        {error && <ErrorBanner message={error} />}
        <InputField
          label="Full Name"
          required
          placeholder="Jordan Patel"
          value={form.full_name}
          onChange={(e) => setForm({ ...form, full_name: e.target.value })}
        />
        <InputField
          label="Email Address"
          type="email"
          required
          placeholder="jordan@university.edu"
          value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })}
        />
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
          <InputField
            label="Phone Number"
            required
            placeholder="+15551234567"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
          />
          <SelectField
            label="Role"
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
          >
            <option value="STUDENT">Student</option>
            <option value="LAB_ASSISTANT">Lab Assistant</option>
            <option value="TECHNICIAN">Technician</option>
          </SelectField>
        </div>
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
          <InputField
            label="Department"
            placeholder="Computer Science"
            value={form.department}
            onChange={(e) => setForm({ ...form, department: e.target.value })}
          />
          <InputField
            label="ID / Roll No."
            placeholder="CS24B1099"
            value={form.identifier_code}
            onChange={(e) => setForm({ ...form, identifier_code: e.target.value })}
          />
        </div>
        <InputField
          label="Password"
          type="password"
          required
          placeholder="Min 8 chars, Aa1@"
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
        />
        <InputField
          label="Confirm Password"
          type="password"
          required
          placeholder="Re-enter password"
          value={form.confirm_password}
          onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
        />
        <div className="flex items-start gap-2 rounded-lg border border-gold/30 bg-gold-soft/50 p-2.5 text-[11px] text-gold-dark dark:bg-gold/10 dark:text-gold">
          <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>Administrator accounts are provisioned solely through secure server configuration.</span>
        </div>
        <Button type="submit" className="w-full" loading={submitting}>
          Register Account
        </Button>
      </form>
      <p className="mt-5 text-center text-xs text-ink-secondary dark:text-ink-dark-secondary">
        Already registered?{' '}
        <Link to="/login" className="font-semibold text-emerald-primary hover:underline dark:text-gold">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
};

export const ForgotPasswordPage: React.FC = () => {
  const toast = useToast();
  const [step, setStep] = useState<'request' | 'reset'>('request');
  const [email, setEmail] = useState('');
  const [token, setToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(false);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post<{ message: string; reset_token?: string; note?: string }>(
        '/auth/forgot-password',
        { email }
      );
      setNotice(res.message + (res.note ? ` ${res.note}` : ''));
      if (res.reset_token) {
        setToken(res.reset_token);
      }
      setStep('reset');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setLoading(true);
    try {
      await api.post('/auth/reset-password', {
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      toast.success('Password reset complete. Please sign in.');
      window.location.href = '/login';
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reset failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title={step === 'request' ? 'Reset password' : 'Set a new password'}
      subtitle="Single-use expiring token verification powered by PostgreSQL."
    >
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}
      {notice && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          <div className="flex items-center gap-2 font-semibold">
            <KeyRound className="h-3.5 w-3.5" />
            Token Generated
          </div>
          <p className="mt-1">{notice}</p>
        </div>
      )}

      {step === 'request' ? (
        <form onSubmit={handleRequest} className="space-y-4">
          <InputField
            label="Registered Email"
            type="email"
            required
            placeholder="you@labpulse.edu"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Button type="submit" className="w-full" loading={loading}>
            Generate Reset Token
          </Button>
        </form>
      ) : (
        <form onSubmit={handleReset} className="space-y-4">
          <InputField
            label="Reset Token"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            className="font-mono text-xs"
          />
          <InputField
            label="New Password"
            type="password"
            required
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
          />
          <InputField
            label="Confirm New Password"
            type="password"
            required
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
          />
          <Button type="submit" className="w-full" loading={loading}>
            Update Password
          </Button>
        </form>
      )}
      <p className="mt-5 text-center text-xs">
        <Link to="/login" className="font-semibold text-emerald-primary hover:underline dark:text-gold">
          Back to Sign In
        </Link>
      </p>
    </AuthLayout>
  );
};
