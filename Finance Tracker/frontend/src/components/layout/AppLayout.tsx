import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Calculator,
  Calendar,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  FileSpreadsheet,
  HandCoins,
  Home,
  Landmark,
  Layers,
  LogOut,
  Menu,
  Moon,
  PiggyBank,
  Receipt,
  Repeat,
  Settings,
  ShieldAlert,
  Sun,
  Target,
  TrendingUp,
  Wallet,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { getPendingOfflineTransactions, syncOfflineQueue } from '../../lib/offlineSync';
import { useToast } from '../ui/Primitives';

const NAV_GROUPS = [
  {
    label: 'Core',
    items: [
      { to: '/', label: 'Home', icon: Home },
      { to: '/expenses', label: 'Expenses', icon: Receipt },
      { to: '/income', label: 'Income', icon: HandCoins },
      { to: '/monthly-summary', label: 'Monthly Summary', icon: Layers },
    ],
  },
  {
    label: 'Accounts & Debt',
    items: [
      { to: '/bank-accounts', label: 'Bank Accounts', icon: Landmark },
      { to: '/credit-cards', label: 'Credit Cards', icon: CreditCard },
      { to: '/liabilities', label: 'Liabilities & EMIs', icon: Wallet },
    ],
  },
  {
    label: 'Investments',
    items: [
      { to: '/investments', label: 'Overview', icon: TrendingUp },
      { to: '/stocks', label: 'Stocks', icon: TrendingUp },
      { to: '/mutual-funds', label: 'Mutual Funds', icon: PiggyBank },
      { to: '/nps-bonds', label: 'NPS, Bonds & FD/RD', icon: Landmark },
    ],
  },
  {
    label: 'Planning & Tax',
    items: [
      { to: '/calculators', label: 'Calculators', icon: Calculator },
      { to: '/budgets', label: 'Budgets', icon: Target },
      { to: '/goals', label: 'Goals & Emergency', icon: ShieldAlert },
      { to: '/recurring', label: 'Recurring & Calendar', icon: Calendar },
      { to: '/tax', label: 'Tax Management', icon: FileSpreadsheet },
    ],
  },
  {
    label: 'Insights & System',
    items: [
      { to: '/analytics', label: 'Analytics & Reports', icon: BarChart3 },
      { to: '/import-export', label: 'Import / Export', icon: Repeat },
      { to: '/settings', label: 'Settings & Security', icon: Settings },
    ],
  },
];

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [online, setOnline] = useState(navigator.onLine);
  const [pendingCount, setPendingCount] = useState(0);
  const { user, logout } = useAuth();
  const { resolvedTheme, setTheme, theme } = useTheme();
  const { showToast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    const checkQueue = async () => {
      try {
        const items = await getPendingOfflineTransactions();
        setPendingCount(items.length);
      } catch {
        // IndexedDB not ready
      }
    };
    checkQueue();

    const handleOnline = async () => {
      setOnline(true);
      const res = await syncOfflineQueue();
      if (res.synced > 0) {
        showToast(`Synced ${res.synced} offline transaction(s)`, 'success');
      }
      checkQueue();
    };
    const handleOffline = () => setOnline(false);
    const handleQueueChange = () => checkQueue();

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    window.addEventListener('offlinequeuechange', handleQueueChange);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
      window.removeEventListener('offlinequeuechange', handleQueueChange);
    };
  }, [showToast]);

  const cycleTheme = () => {
    const order = ['light', 'dark', 'system'] as const;
    const next = order[(order.indexOf(theme) + 1) % order.length];
    setTheme(next);
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden md:flex flex-col border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 transition-all duration-200 shrink-0 ${
          collapsed ? 'w-20' : 'w-64'
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          {!collapsed && (
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-navy-700 to-blue-600 flex items-center justify-center text-white font-bold text-sm">
                ₹
              </div>
              <span className="font-bold text-base tracking-tight">WealthPulse</span>
            </div>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              {!collapsed && (
                <p className="px-3 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  {group.label}
                </p>
              )}
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      className={({ isActive }) =>
                        `flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition-colors ${
                          isActive
                            ? 'bg-navy-50 text-navy-700 dark:bg-blue-950/60 dark:text-blue-300'
                            : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                        }`
                      }
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
          {!collapsed && (
            <div className="min-w-0">
              <p className="text-xs font-semibold truncate">{user?.full_name}</p>
              <p className="text-[11px] text-slate-500 truncate">{user?.email}</p>
            </div>
          )}
          <button
            onClick={logout}
            title="Logout"
            className="p-2 rounded-lg hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-600"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 sm:h-16 px-4 sm:px-6 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md sticky top-0 z-30 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 md:hidden">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-navy-700 to-blue-600 flex items-center justify-center text-white font-bold text-xs">
              ₹
            </div>
            <span className="font-bold text-sm">WealthPulse</span>
          </div>
          <div className="hidden md:block text-xs text-slate-500 dark:text-slate-400">
            INR (₹) · Asia/Kolkata · FY Apr–Mar
          </div>

          <div className="flex items-center gap-2">
            <div
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
                online
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300'
                  : 'bg-amber-50 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300'
              }`}
            >
              {online ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              <span className="hidden sm:inline">{online ? 'Synced' : 'Offline'}</span>
              {pendingCount > 0 && <span>({pendingCount})</span>}
            </div>

            <button
              onClick={cycleTheme}
              className="p-2 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
              title={`Theme: ${theme}`}
            >
              {resolvedTheme === 'dark' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>
            <button
              onClick={() => navigate('/settings')}
              className="md:hidden p-2 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Settings"
            >
              <Settings className="w-4 h-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 pb-24 md:pb-8 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Navigation Bar (5 Primary Tabs) */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-white/95 dark:bg-slate-900/95 backdrop-blur-md border-t border-slate-200 dark:border-slate-800 px-2 py-1.5 flex items-center justify-around">
        {[
          { to: '/', label: 'Home', icon: Home },
          { to: '/expenses', label: 'Transactions', icon: Receipt },
          { to: '/investments', label: 'Investments', icon: TrendingUp },
          { to: '/analytics', label: 'Analytics', icon: BarChart3 },
          { to: '/more', label: 'More', icon: Menu },
        ].map((tab) => {
          const Icon = tab.icon;
          return (
            <NavLink
              key={tab.to}
              to={tab.to}
              end={tab.to === '/'}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl text-[11px] font-medium ${
                  isActive ? 'text-navy-700 dark:text-blue-400' : 'text-slate-500 dark:text-slate-400'
                }`
              }
            >
              <Icon className="w-5 h-5" />
              <span>{tab.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
