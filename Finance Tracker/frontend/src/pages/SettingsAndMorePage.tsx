import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  Calculator,
  Calendar,
  CreditCard,
  FileSpreadsheet,
  HandCoins,
  Landmark,
  Layers,
  PiggyBank,
  Repeat,
  Settings,
  Shield,
  ShieldAlert,
  Target,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import { apiFetch } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { formatDateIST } from '../lib/format';
import { Badge, Button, Card } from '../components/ui/Primitives';

export function SettingsPage() {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { data: logs = [] } = useQuery({ queryKey: ['audit-logs'], queryFn: () => apiFetch<any[]>('/audit-logs') });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">🔒 Settings, Security & Audit Trail</h1>
        <p className="text-sm text-slate-500">Theme preferences, Android biometrics, and immutable financial audit logs</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <h2 className="font-semibold">Appearance</h2>
          <div className="flex gap-2">
            {(['light', 'dark', 'system'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setTheme(m)}
                className={`px-4 py-2 rounded-xl text-sm capitalize font-medium ${
                  theme === m
                    ? 'bg-navy-700 text-white dark:bg-blue-600'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold"><Shield className="w-4 h-4 text-emerald-600" /> Account & Security</div>
          <p className="text-sm text-slate-600 dark:text-slate-300">{user?.full_name} ({user?.email})</p>
          <p className="text-xs text-slate-500">Currency: {user?.currency} · Timezone: {user?.timezone}</p>
          <Button variant="danger" onClick={logout}>Sign Out</Button>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="font-semibold mb-3">Recent Audit Trail (Historical Preservation)</h2>
        {logs.length === 0 ? (
          <p className="text-sm text-slate-500">No audit events recorded yet.</p>
        ) : (
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {logs.map((l) => (
              <div key={l.id} className="flex items-center justify-between text-xs py-2 border-b border-slate-100 dark:border-slate-800">
                <div>
                  <Badge tone="info">{l.action}</Badge> <span className="font-medium ml-2">{l.summary}</span>
                </div>
                <span className="text-slate-400">{formatDateIST(l.created_at)}</span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

export function MoreHubPage() {
  const navigate = useNavigate();
  const items = [
    { label: 'Income & Dividends', path: '/income', icon: HandCoins },
    { label: 'Monthly Summary', path: '/monthly-summary', icon: Layers },
    { label: 'Bank Accounts', path: '/bank-accounts', icon: Landmark },
    { label: 'Credit Cards', path: '/credit-cards', icon: CreditCard },
    { label: 'Liabilities & EMIs', path: '/liabilities', icon: Wallet },
    { label: 'Stocks (FIFO)', path: '/stocks', icon: TrendingUp },
    { label: 'Mutual Funds', path: '/mutual-funds', icon: PiggyBank },
    { label: 'NPS, Bonds & FD/RD', path: '/nps-bonds', icon: Landmark },
    { label: 'Calculators (16)', path: '/calculators', icon: Calculator },
    { label: 'Budgets', path: '/budgets', icon: Target },
    { label: 'Goals & Emergency Fund', path: '/goals', icon: ShieldAlert },
    { label: 'Recurring & Calendar', path: '/recurring', icon: Calendar },
    { label: 'Tax Management', path: '/tax', icon: FileSpreadsheet },
    { label: 'Import / Export', path: '/import-export', icon: Repeat },
    { label: 'Settings & Security', path: '/settings', icon: Settings },
  ];

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">All Modules</h1>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {items.map((it) => {
          const Icon = it.icon;
          return (
            <Card key={it.path} onClick={() => navigate(it.path)} className="p-4 flex flex-col items-start gap-2">
              <Icon className="w-5 h-5 text-navy-700 dark:text-blue-400" />
              <span className="text-xs font-semibold">{it.label}</span>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
