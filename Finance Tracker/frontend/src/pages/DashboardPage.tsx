import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  CreditCard,
  HandCoins,
  Landmark,
  Receipt,
  ShieldAlert,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts';
import { apiFetch } from '../lib/api';
import { formatDateIST, formatINR, getCurrentIndianFY } from '../lib/format';
import { Card, EmptyState, SkeletonCard, StatCard } from '../components/ui/Primitives';

interface DashboardData {
  period: { start_date: string; end_date: string; fy: string };
  cards: {
    total_salary_received: number;
    total_other_income: number;
    current_month_expenses: number;
    outstanding_liabilities: number;
    current_investment_value: number;
    total_assets: number;
    credit_card_outstanding: number;
    emergency_accessible_investments: number;
    net_worth: number;
  };
  allocation: Record<string, number>;
  recent_transactions: Array<{
    id: number;
    transaction_date: string;
    direction: string;
    amount: number;
    category_tag: string;
    description: string;
  }>;
}

const COLORS = ['#1e3a5f', '#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#64748b'];

export function DashboardPage() {
  const navigate = useNavigate();
  const [filterMode, setFilterMode] = useState<'current_month' | 'prev_month' | 'fy' | 'custom'>('current_month');
  const [customStart, setCustomStart] = useState('');
  const [customEnd, setCustomEnd] = useState('');

  const buildQuery = () => {
    const now = new Date();
    if (filterMode === 'fy') return `?fy=${getCurrentIndianFY(now)}`;
    const localISO = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    if (filterMode === 'current_month') {
      return `?start_date=${localISO(new Date(now.getFullYear(), now.getMonth(), 1))}&end_date=${localISO(now)}`;
    }
    if (filterMode === 'prev_month') {
      const start = localISO(new Date(now.getFullYear(), now.getMonth() - 1, 1));
      const end = localISO(new Date(now.getFullYear(), now.getMonth(), 0));
      return `?start_date=${start}&end_date=${end}`;
    }
    if (filterMode === 'custom' && customStart && customEnd) {
      return `?start_date=${customStart}&end_date=${customEnd}`;
    }
    return '';
  };

  const { data, isLoading } = useQuery({
    queryKey: ['dashboard-summary', filterMode, customStart, customEnd],
    queryFn: () => apiFetch<DashboardData>(`/dashboard/summary${buildQuery()}`),
  });
  const { data: analytics } = useQuery({
    queryKey: ['dashboard-analytics', filterMode, customStart, customEnd],
    queryFn: () => apiFetch<{ monthly: Array<{ month: string; income: number; expenses: number; investments: number }> }>(`/analytics/summary${buildQuery()}`),
    enabled: filterMode !== 'custom' || Boolean(customStart && customEnd),
  });
  const monthly = (analytics?.monthly || []).map((item) => ({
    ...item, income: Number(item.income), expenses: Number(item.expenses), investments: Number(item.investments),
  }));

  const allocationData = data
    ? Object.entries(data.allocation)
        .filter(([, v]) => Number(v) > 0)
        .map(([name, value]) => ({ name, value: Number(value) }))
    : [];

  const assetVsLiability = data
    ? [
        { name: 'Total Assets', amount: Number(data.cards.total_assets) },
        { name: 'Liabilities', amount: Number(data.cards.outstanding_liabilities) },
        { name: 'Net Worth', amount: Number(data.cards.net_worth) },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Financial Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time overview across accounts, liabilities, and investments
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {([
            ['current_month', 'Current Month'],
            ['prev_month', 'Previous Month'],
            ['fy', `FY ${getCurrentIndianFY()}`],
            ['custom', 'Custom'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setFilterMode(key)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-colors ${
                filterMode === key
                  ? 'bg-navy-700 text-white dark:bg-blue-600'
                  : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {filterMode === 'custom' && (
        <Card className="p-4 flex flex-wrap items-center gap-3">
          <input
            type="date"
            value={customStart}
            onChange={(e) => setCustomStart(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
          />
          <span className="text-xs text-slate-500">to</span>
          <input
            type="date"
            value={customEnd}
            onChange={(e) => setCustomEnd(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
          />
        </Card>
      )}

      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          <StatCard
            title="💰 Total Salary Received"
            value={formatINR(data?.cards.total_salary_received)}
            tone="success"
            icon={<HandCoins className="w-5 h-5" />}
            onClick={() => navigate('/income')}
          />
          <StatCard
            title="✨ Total Other Income"
            value={formatINR(data?.cards.total_other_income)}
            tone="primary"
            icon={<HandCoins className="w-5 h-5" />}
            onClick={() => navigate('/income')}
          />
          <StatCard
            title="📉 Period Expenses"
            value={formatINR(data?.cards.current_month_expenses)}
            tone="danger"
            icon={<Receipt className="w-5 h-5" />}
            onClick={() => navigate('/expenses')}
          />
          <StatCard
            title="📈 Current Investments"
            value={formatINR(data?.cards.current_investment_value)}
            tone="success"
            icon={<TrendingUp className="w-5 h-5" />}
            onClick={() => navigate('/investments')}
          />
          <StatCard
            title="🏦 Total Assets"
            value={formatINR(data?.cards.total_assets)}
            tone="primary"
            icon={<Landmark className="w-5 h-5" />}
            onClick={() => navigate('/bank-accounts')}
          />
          <StatCard
            title="💳 Credit Card Outstanding"
            value={formatINR(data?.cards.credit_card_outstanding)}
            tone="warning"
            icon={<CreditCard className="w-5 h-5" />}
            onClick={() => navigate('/credit-cards')}
          />
          <StatCard
            title="🧾 Outstanding Liabilities"
            value={formatINR(data?.cards.outstanding_liabilities)}
            tone="danger"
            icon={<Wallet className="w-5 h-5" />}
            onClick={() => navigate('/liabilities')}
          />
          <StatCard
            title="🛡️ Emergency Accessible"
            value={formatINR(data?.cards.emergency_accessible_investments)}
            subtitle={`Net Worth: ${formatINR(data?.cards.net_worth)}`}
            tone="success"
            icon={<ShieldAlert className="w-5 h-5" />}
            onClick={() => navigate('/goals')}
          />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Investment Allocation</h2>
          {allocationData.length === 0 ? (
            <EmptyState
              icon={<TrendingUp className="w-6 h-6" />}
              title="No investments recorded yet"
              description="Add stocks, mutual funds, NPS, bonds, or FDs to view your asset allocation."
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={allocationData} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={3}>
                    {allocationData.map((_, idx) => (
                      <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val: number) => formatINR(val)} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Assets vs Liabilities</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={assetVsLiability}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip formatter={(val: number) => formatINR(val)} />
                <Bar dataKey="amount" fill="#1e3a5f" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Income vs Expenses</h2>
          {!monthly.some((m) => m.income || m.expenses) ? (
            <EmptyState icon={<Receipt className="w-6 h-6" />} title="No income or expense data" description="Record transactions to see the selected period." />
          ) : <div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthly}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.15} /><XAxis dataKey="month" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 11 }} />
            <Tooltip formatter={(value: number) => formatINR(value)} /><Bar dataKey="income" fill="#10b981" name="Income" /><Bar dataKey="expenses" fill="#ef4444" name="Personal expenses" />
          </BarChart></ResponsiveContainer></div>}
        </Card>
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Investment Contributions</h2>
          {!monthly.some((m) => m.investments) ? (
            <EmptyState icon={<TrendingUp className="w-6 h-6" />} title="No investment contributions" description="Record investments to see contributions for this period." />
          ) : <div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthly}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.15} /><XAxis dataKey="month" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 11 }} />
            <Tooltip formatter={(value: number) => formatINR(value)} /><Bar dataKey="investments" fill="#2563eb" name="Contributions" />
          </BarChart></ResponsiveContainer></div>}
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-4">Recent Ledger Activity</h2>
        {!data?.recent_transactions?.length ? (
          <EmptyState
            icon={<Receipt className="w-6 h-6" />}
            title="No ledger activity yet"
            description="Your recorded expenses, income, credit card payments, and investments will appear here."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <th className="pb-2">Date</th>
                  <th className="pb-2">Description</th>
                  <th className="pb-2">Tag</th>
                  <th className="pb-2 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.recent_transactions.map((tx) => (
                  <tr key={tx.id}>
                    <td className="py-2.5 text-slate-500">{formatDateIST(tx.transaction_date)}</td>
                    <td className="py-2.5 font-medium">{tx.description}</td>
                    <td className="py-2.5 text-xs uppercase text-slate-500">{tx.category_tag}</td>
                    <td
                      className={`py-2.5 text-right font-semibold tabular-nums ${
                        tx.direction === 'credit' ? 'text-emerald-600' : 'text-rose-600'
                      }`}
                    >
                      {tx.direction === 'credit' ? '+' : '-'}
                      {formatINR(tx.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
