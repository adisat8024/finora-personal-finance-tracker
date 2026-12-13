import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Landmark, PiggyBank, ShieldAlert, TrendingUp } from 'lucide-react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import { apiFetch } from '../lib/api';
import { formatINR } from '../lib/format';
import { Card, EmptyState, StatCard } from '../components/ui/Primitives';

const COLORS = ['#1e3a5f', '#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#64748b'];

export function InvestmentsOverviewPage() {
  const navigate = useNavigate();
  const { data } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: () => apiFetch<any>('/dashboard/summary'),
  });

  const allocation = data?.allocation
    ? Object.entries(data.allocation)
        .filter(([, v]) => Number(v) > 0)
        .map(([name, value]) => ({ name, value: Number(value) }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">📈 Investment Overview</h1>
        <p className="text-sm text-slate-500">Centralized portfolio across Stocks, Mutual Funds, NPS, Bonds, FD/RD & PPF</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Current Portfolio Value"
          value={formatINR(data?.cards?.current_investment_value)}
          tone="primary"
          icon={<TrendingUp className="w-5 h-5" />}
        />
        <StatCard
          title="Emergency Accessible"
          value={formatINR(data?.cards?.emergency_accessible_investments)}
          tone="success"
          icon={<ShieldAlert className="w-5 h-5" />}
          onClick={() => navigate('/goals')}
        />
        <StatCard
          title="Stocks Portfolio"
          value={formatINR(data?.allocation?.Stocks)}
          tone="primary"
          icon={<TrendingUp className="w-5 h-5" />}
          onClick={() => navigate('/stocks')}
        />
        <StatCard
          title="Mutual Funds"
          value={formatINR(data?.allocation?.['Mutual Funds'])}
          tone="primary"
          icon={<PiggyBank className="w-5 h-5" />}
          onClick={() => navigate('/mutual-funds')}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Asset Allocation</h2>
          {allocation.length === 0 ? (
            <EmptyState icon={<Landmark className="w-6 h-6" />} title="No investments yet" description="Start by adding Stocks, Mutual Funds, NPS, Bonds, or Fixed Deposits." />
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={allocation} dataKey="value" nameKey="name" innerRadius={60} outerRadius={95} paddingAngle={3}>
                    {allocation.map((_, i) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v: number) => formatINR(v)} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold">Investment Modules</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {[
              { title: 'Stocks (FIFO)', desc: 'Lots, corporate actions & watchlist', path: '/stocks' },
              { title: 'Mutual Funds', desc: 'SIP, lumpsum, XIRR & AMFI NAV', path: '/mutual-funds' },
              { title: 'NPS Tier I & II', desc: 'Equity, corporate & govt debt split', path: '/nps-bonds' },
              { title: 'Bonds, FD & RD', desc: 'Interest vs principal tracking', path: '/nps-bonds' },
            ].map((m) => (
              <button
                key={m.title}
                onClick={() => navigate(m.path)}
                className="text-left p-4 rounded-xl border border-slate-200 dark:border-slate-800 hover:border-navy-600 transition-colors"
              >
                <p className="font-semibold text-sm">{m.title}</p>
                <p className="text-xs text-slate-500 mt-1">{m.desc}</p>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
