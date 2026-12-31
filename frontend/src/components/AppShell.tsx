import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  CalendarClock,
  ClipboardList,
  FileDown,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  Monitor,
  Moon,
  QrCode,
  Search,
  ShieldCheck,
  Star,
  Sun,
  UserCircle,
  Users,
  Wrench,
  X,
  Package,
} from 'lucide-react';
import { BrandLogo, StatusBadge } from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useTheme } from '@/hooks/useTheme';
import { useLiveUpdates } from '@/hooks/useLiveUpdates';
import { api } from '@/services/api';
import type { NotificationItem, UserRole } from '@/types';
import { formatDateTime, humanizeEnum } from '@/utils/format';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
}

const NAV_BY_ROLE: Record<UserRole, NavItem[]> = {
  STUDENT: [
    { to: '/student', label: 'Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: '/student/labs', label: 'Labs & Availability', icon: <Building2 className="h-4 w-4" /> },
    { to: '/student/report', label: 'Report Fault', icon: <ClipboardList className="h-4 w-4" /> },
    { to: '/student/complaints', label: 'My Complaints', icon: <Activity className="h-4 w-4" /> },
    { to: '/student/reservations', label: 'My Reservations', icon: <CalendarClock className="h-4 w-4" /> },
    { to: '/student/announcements', label: 'Announcements', icon: <Megaphone className="h-4 w-4" /> },
    { to: '/student/feedback', label: 'Repair Feedback', icon: <Star className="h-4 w-4" /> },
    { to: '/student/profile', label: 'Profile', icon: <UserCircle className="h-4 w-4" /> },
  ],
  LAB_ASSISTANT: [
    { to: '/assistant', label: 'Lab Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: '/assistant/computers', label: 'Computers', icon: <Monitor className="h-4 w-4" /> },
    { to: '/assistant/complaints', label: 'Complaints & Verify', icon: <ClipboardList className="h-4 w-4" /> },
    { to: '/assistant/maintenance', label: 'Maintenance', icon: <Wrench className="h-4 w-4" /> },
    { to: '/assistant/qr', label: 'QR Codes', icon: <QrCode className="h-4 w-4" /> },
    { to: '/assistant/announcements', label: 'Announcements', icon: <Megaphone className="h-4 w-4" /> },
    { to: '/assistant/reports', label: 'Reports', icon: <FileDown className="h-4 w-4" /> },
    { to: '/assistant/profile', label: 'Profile', icon: <UserCircle className="h-4 w-4" /> },
  ],
  TECHNICIAN: [
    { to: '/technician', label: 'Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: '/technician/assignments', label: 'Assigned Repairs', icon: <ClipboardList className="h-4 w-4" /> },
    { to: '/technician/maintenance', label: 'Maintenance Log', icon: <Wrench className="h-4 w-4" /> },
    { to: '/technician/spare-parts', label: 'Spare Parts', icon: <Package className="h-4 w-4" /> },
    { to: '/technician/analytics', label: 'Performance', icon: <BarChart3 className="h-4 w-4" /> },
    { to: '/technician/profile', label: 'Profile', icon: <UserCircle className="h-4 w-4" /> },
  ],
  ADMIN: [
    { to: '/admin', label: 'Live Dashboard', icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: '/admin/users', label: 'User Management', icon: <Users className="h-4 w-4" /> },
    { to: '/admin/labs', label: 'Laboratories', icon: <Building2 className="h-4 w-4" /> },
    { to: '/admin/computers', label: 'Computers', icon: <Monitor className="h-4 w-4" /> },
    { to: '/admin/qr', label: 'QR Management', icon: <QrCode className="h-4 w-4" /> },
    { to: '/admin/complaints', label: 'Complaints & SLA', icon: <ClipboardList className="h-4 w-4" /> },
    { to: '/admin/maintenance', label: 'Maintenance', icon: <Wrench className="h-4 w-4" /> },
    { to: '/admin/spare-parts', label: 'Spare Parts', icon: <Package className="h-4 w-4" /> },
    { to: '/admin/reservations', label: 'Reservations', icon: <CalendarClock className="h-4 w-4" /> },
    { to: '/admin/analytics', label: 'Analytics', icon: <BarChart3 className="h-4 w-4" /> },
    { to: '/admin/reports', label: 'CSV Reports', icon: <FileDown className="h-4 w-4" /> },
    { to: '/admin/announcements', label: 'Announcements', icon: <Megaphone className="h-4 w-4" /> },
    { to: '/admin/audit-logs', label: 'Audit Logs', icon: <ShieldCheck className="h-4 w-4" /> },
    { to: '/admin/profile', label: 'Profile', icon: <UserCircle className="h-4 w-4" /> },
  ],
};

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [globalSearch, setGlobalSearch] = useState('');

  const loadNotifications = async () => {
    try {
      const [list, countRes] = await Promise.all([
        api.get<NotificationItem[]>('/notifications'),
        api.get<{ unread_count: number }>('/notifications/unread-count'),
      ]);
      setNotifications(list);
      setUnreadCount(countRes.unread_count);
    } catch {
      // ignore transient error
    }
  };

  useEffect(() => {
    void loadNotifications();
  }, []);

  const { connected } = useLiveUpdates(() => {
    void loadNotifications();
  });

  if (!user) return null;
  const navItems = NAV_BY_ROLE[user.role] || NAV_BY_ROLE.STUDENT;

  const handleMarkAllRead = async () => {
    await api.post('/notifications/read-all');
    await loadNotifications();
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!globalSearch.trim()) return;
    const base = user.role === 'ADMIN' ? '/admin/computers' : user.role === 'LAB_ASSISTANT' ? '/assistant/computers' : user.role === 'TECHNICIAN' ? '/technician/assignments' : '/student/labs';
    navigate(`${base}?q=${encodeURIComponent(globalSearch.trim())}`);
    setGlobalSearch('');
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-emerald-deep text-white">
      <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
        <Link to={navItems[0].to}>
          <BrandLogo light />
        </Link>
        <button
          type="button"
          className="rounded-lg p-1 text-white/70 hover:bg-white/10 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === navItems[0].to}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3.5 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-emerald-primary text-white shadow-sm ring-1 ring-gold/40'
                  : 'text-white/75 hover:bg-white/10 hover:text-white'
              }`
            }
          >
            <span className="text-gold">{item.icon}</span>
            <span className="truncate">{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-white/10 p-4">
        <div className="mb-3 rounded-lg bg-white/5 px-3 py-2.5">
          <div className="truncate text-sm font-semibold text-white">{user.full_name}</div>
          <div className="mt-0.5 flex items-center justify-between text-xs text-white/65">
            <span>{humanizeEnum(user.role)}</span>
            <span className="h-2 w-2 rounded-full bg-gold" />
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-white/15 px-3 py-2 text-xs font-semibold text-white/85 transition-colors hover:bg-white/10 hover:text-white"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas dark:bg-canvas-dark">
      {/* Desktop Sidebar */}
      <aside className="no-print sticky top-0 hidden h-screen w-64 shrink-0 lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile Sidebar Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64 shrink-0 shadow-2xl">{sidebarContent}</div>
          <button
            type="button"
            className="flex-1 bg-black/40"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          />
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-line bg-surface/95 px-4 backdrop-blur sm:px-6 dark:border-line-dark dark:bg-surface-dark/95">
          <div className="flex flex-1 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-2 text-ink hover:bg-canvas lg:hidden dark:text-ink-dark dark:hover:bg-line-dark"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <form onSubmit={handleSearchSubmit} className="relative hidden max-w-md flex-1 sm:block">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-secondary" />
              <input
                type="search"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search computers, labs, or tickets..."
                className="w-full rounded-lg border border-line bg-canvas/70 py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-secondary/80 focus:border-emerald-primary focus:bg-white focus:outline-none dark:border-line-dark dark:bg-surface-elevated dark:text-ink-dark"
              />
            </form>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <div
              className="hidden items-center gap-1.5 rounded-full border border-line bg-canvas px-2.5 py-1 text-[11px] font-semibold text-ink-secondary sm:flex dark:border-line-dark dark:bg-surface-elevated dark:text-ink-dark-secondary"
              title="Real-time WebSocket stream status"
            >
              <span className={`h-2 w-2 rounded-full ${connected ? 'bg-emerald-500' : 'bg-amber-400'}`} />
              {connected ? 'Live' : 'Syncing'}
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              className="rounded-lg border border-line p-2 text-ink-secondary transition-colors hover:bg-canvas hover:text-ink dark:border-line-dark dark:text-ink-dark-secondary dark:hover:bg-line-dark dark:hover:text-gold"
              aria-label="Toggle color theme"
            >
              {theme === 'light' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>

            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  if (!notifOpen) void loadNotifications();
                }}
                className="relative rounded-lg border border-line p-2 text-ink-secondary transition-colors hover:bg-canvas hover:text-ink dark:border-line-dark dark:text-ink-dark-secondary dark:hover:bg-line-dark"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 overflow-hidden rounded-xl border border-line bg-surface shadow-modal dark:border-line-dark dark:bg-surface-dark">
                  <div className="flex items-center justify-between border-b border-line px-4 py-3 dark:border-line-dark">
                    <span className="text-sm font-bold text-ink dark:text-ink-dark">Notifications</span>
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={handleMarkAllRead}
                        className="text-xs font-semibold text-emerald-primary hover:underline dark:text-gold"
                      >
                        Mark all read
                      </button>
                    )}
                  </div>
                  <div className="max-h-80 divide-y divide-line overflow-y-auto dark:divide-line-dark">
                    {notifications.length === 0 ? (
                      <p className="px-4 py-6 text-center text-xs text-ink-secondary">
                        You are all caught up.
                      </p>
                    ) : (
                      notifications.slice(0, 10).map((n) => (
                        <div
                          key={n.id}
                          className={`px-4 py-3 text-xs ${!n.is_read ? 'bg-emerald-soft/40 dark:bg-emerald-primary/10' : ''}`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-ink dark:text-ink-dark">{n.title}</span>
                            <StatusBadge status={n.notification_type} className="!px-1.5 !py-0 !text-[9px]" />
                          </div>
                          <p className="mt-1 text-ink-secondary dark:text-ink-dark-secondary">{n.message}</p>
                          <p className="mt-1 text-[10px] text-ink-secondary/75">{formatDateTime(n.created_at)}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <Link
              to={`${navItems[0].to}/profile`}
              className="hidden items-center gap-2 rounded-lg border border-line bg-canvas/50 px-2.5 py-1.5 text-xs font-semibold text-ink hover:bg-canvas md:flex dark:border-line-dark dark:bg-surface-elevated dark:text-ink-dark"
            >
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-primary text-[11px] font-bold text-gold">
                {user.full_name.charAt(0).toUpperCase()}
              </span>
              <span className="max-w-[110px] truncate">{user.full_name}</span>
            </Link>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
};
