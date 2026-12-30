import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  QrCode,
  ShieldCheck,
  Wrench,
  Moon,
  Sun,
} from 'lucide-react';
import { BrandLogo } from '@/components/ui';
import { useAuth, getDashboardPathForRole } from '@/hooks/useAuth';
import { useTheme } from '@/hooks/useTheme';

const FEATURES = [
  {
    icon: <QrCode className="h-5 w-5" />,
    title: 'QR-Based Fault Reporting',
    desc: 'Scan a workstation bezel sticker to identify the exact computer, verify its status, and file a photo-backed ticket in seconds.',
  },
  {
    icon: <Activity className="h-5 w-5" />,
    title: 'Live Availability Grid',
    desc: 'WebSocket-powered lab views show available, occupied, faulty, maintenance, and offline systems without manual refreshes.',
  },
  {
    icon: <CalendarClock className="h-5 w-5" />,
    title: 'Concurrency-Safe Reservations',
    desc: 'PostgreSQL row locking and btree_gist exclusion constraints prevent overlapping bookings across simultaneous student requests.',
  },
  {
    icon: <Wrench className="h-5 w-5" />,
    title: 'Technician & Maintenance Logbook',
    desc: 'Full lifecycle tracking from verification and assignment through diagnosis, replaced components, repair costs, and feedback.',
  },
  {
    icon: <ShieldCheck className="h-5 w-5" />,
    title: 'Smart Escalation & Health Scores',
    desc: 'Severity-based SLA deadlines flag overdue tickets while transparent formulas compute real-time laboratory health percentages.',
  },
  {
    icon: <CheckCircle2 className="h-5 w-5" />,
    title: 'Audit Trail & CSV Reports',
    desc: 'Every mutation is recorded in PostgreSQL audit logs with one-click CSV exports for inventory, maintenance, and workload.',
  },
];

export const LandingPage: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-canvas text-ink dark:bg-canvas-dark dark:text-ink-dark">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur dark:border-line-dark dark:bg-surface-dark/95">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <BrandLogo />
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              className="rounded-lg border border-line p-2 text-ink-secondary hover:bg-canvas dark:border-line-dark dark:text-ink-dark-secondary dark:hover:bg-line-dark"
              aria-label="Toggle theme"
            >
              {theme === 'light' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>
            {isAuthenticated && user ? (
              <Link to={getDashboardPathForRole(user.role)} className="lp-btn-primary !py-2">
                Open Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="lp-btn-secondary !py-2">
                  Sign In
                </Link>
                <Link to="/register" className="lp-btn-primary hidden !py-2 sm:inline-flex">
                  Create Account
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="border-b border-line bg-emerald-deep text-white dark:border-line-dark">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:px-8 lg:py-24">
          <div className="lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-gold/40 bg-white/5 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-gold">
              Campus Infrastructure Platform
            </div>
            <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl">
              Smart Computer Lab Management &amp; Fault Monitoring.
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-white/80 sm:text-lg">
              Replace paper complaint registers with QR-based reporting, live workstation availability,
              verified technician workflows, concurrency-safe seat reservations, and transparent
              maintenance analytics backed by PostgreSQL 16.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/login" className="lp-btn-gold">
                Launch LabPulse
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/register"
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/25 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-white/10"
              >
                Student Registration
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-white/15 bg-white/5 p-6 backdrop-blur-sm">
              <div className="flex items-center justify-between border-b border-white/10 pb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-gold">
                  Four Role-Specific Portals
                </span>
                <span className="inline-flex items-center gap-1.5 text-xs text-emerald-300">
                  <span className="h-2 w-2 rounded-full bg-emerald-400" />
                  PostgreSQL 16 + Live WS
                </span>
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
                {[
                  { role: 'Student', desc: 'QR fault reports, seat booking & tracking' },
                  { role: 'Lab Assistant', desc: 'Verify issues, assign techs & grid control' },
                  { role: 'Technician', desc: 'Repairs, parts log & progress photos' },
                  { role: 'Administrator', desc: 'Labs, inventory, SLA analytics & audit logs' },
                ].map((item) => (
                  <div key={item.role} className="rounded-xl border border-white/10 bg-emerald-sidebar/80 p-3.5">
                    <div className="font-semibold text-white">{item.role}</div>
                    <p className="mt-1 text-xs leading-snug text-white/70">{item.desc}</p>
                  </div>
                ))}
              </div>
              <p className="mt-4 border-t border-white/10 pt-3 text-[11px] leading-relaxed text-white/65">
                Status Transparency: Computer states reflect verified user reports and staff updates —
                never simulated hardware telemetry.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
            Engineered for real university operations
          </h2>
          <p className="mt-2 text-sm text-ink-secondary dark:text-ink-dark-secondary">
            Every workflow runs end-to-end against PostgreSQL 16 with strict validation, role-based access control, and Docker Compose deployment.
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feat) => (
            <div key={feat.title} className="lp-card p-6 transition-shadow hover:shadow-card-hover">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-soft text-emerald-primary dark:bg-emerald-primary/20 dark:text-gold">
                {feat.icon}
              </div>
              <h3 className="mt-4 text-base font-bold">{feat.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-secondary dark:text-ink-dark-secondary">
                {feat.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-line bg-surface py-8 dark:border-line-dark dark:bg-surface-dark">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 text-xs text-ink-secondary sm:flex-row sm:px-6 lg:px-8 dark:text-ink-dark-secondary">
          <BrandLogo />
          <p>LabPulse — Smart Computer Lab Management &amp; Fault Monitoring System</p>
        </div>
      </footer>
    </div>
  );
};
