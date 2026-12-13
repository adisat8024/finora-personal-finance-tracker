import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BarChart3, Download, FileSpreadsheet, Upload } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiFetch, apiUrl, getAccessToken } from '../lib/api';
import { formatINR, getCurrentIndianFY } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

const COLORS = ['#1e3a5f', '#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899'];

export function TaxManagementPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [fy, setFy] = useState(getCurrentIndianFY());
  const [regime, setRegime] = useState<'new' | 'old'>('new');
  const [salary, setSalary] = useState('');
  const [otherInc, setOtherInc] = useState('0');
  const [stcg, setStcg] = useState('0');
  const [ltcg, setLtcg] = useState('0');
  const [ded80c, setDed80c] = useState('0');
  const [dedNps, setDedNps] = useState('0');
  const [tds, setTds] = useState('0');

  const { data: records = [] } = useQuery({ queryKey: ['tax-records'], queryFn: () => apiFetch<any[]>('/tax') });

  const mut = useMutation({
    mutationFn: (payload: any) => apiFetch('/tax', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Tax record & estimate updated');
      qc.invalidateQueries({ queryKey: ['tax-records'] });
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Tax Management (India FY)</h1>
          <p className="text-sm text-slate-500">New vs Old regime estimator, STCG/LTCG, TDS, Form 16/26AS/AIS tracking</p>
        </div>
        <Badge tone="warning">Estimated vs Actual Tax</Badge>
      </div>

      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            mut.mutate({
              financial_year: fy,
              regime,
              salary_income: Number(salary),
              other_income: Number(otherInc),
              stcg_amount: Number(stcg),
              ltcg_amount: Number(ltcg),
              deductions_80c: Number(ded80c),
              deductions_80ccd1b: Number(dedNps),
              tds_paid: Number(tds),
            });
          }}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          <div>
            <label className="block text-xs font-medium mb-1">Financial Year</label>
            <input value={fy} onChange={(e) => setFy(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Tax Regime</label>
            <select value={regime} onChange={(e) => setRegime(e.target.value as 'new' | 'old')} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
              <option value="new">New Regime</option>
              <option value="old">Old Regime</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Salary Income (₹)</label>
            <input type="number" value={salary} onChange={(e) => setSalary(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Other / Interest Income (₹)</label>
            <input type="number" value={otherInc} onChange={(e) => setOtherInc(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">STCG (₹)</label>
            <input type="number" value={stcg} onChange={(e) => setStcg(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">LTCG (₹)</label>
            <input type="number" value={ltcg} onChange={(e) => setLtcg(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">80C / 80CCD(1B) (₹)</label>
            <input type="number" value={ded80c} onChange={(e) => setDed80c(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">TDS Paid (₹)</label>
            <input type="number" value={tds} onChange={(e) => setTds(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div className="sm:col-span-2 lg:col-span-4 flex justify-end">
            <Button type="submit">Calculate & Save FY Tax</Button>
          </div>
        </form>
      </Card>

      {records.length === 0 ? (
        <EmptyState icon={<FileSpreadsheet className="w-6 h-6" />} title="No tax records saved" description="Enter your FY income and deductions above to compute your estimated tax." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {records.map(({ record, estimate }) => (
            <Card key={record.id} className="p-5 space-y-2">
              <div className="flex justify-between">
                <h3 className="font-semibold">FY {record.financial_year} ({record.regime.toUpperCase()} Regime)</h3>
                <Badge tone="info">Estimate</Badge>
              </div>
              <p className="text-2xl font-bold tabular-nums">{formatINR(estimate.estimated_total_tax)}</p>
              <p className="text-xs text-slate-500">
                Slab: {formatINR(estimate.slab_tax)} · STCG: {formatINR(estimate.stcg_tax)} · LTCG: {formatINR(estimate.ltcg_tax)} · Cess: {formatINR(estimate.health_and_education_cess)}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function AnalyticsPage() {
  const { showToast } = useToast();
  const [range, setRange] = useState<'12m' | 'fy' | 'custom'>('12m');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const query = range === 'fy'
    ? `?fy=${encodeURIComponent(getCurrentIndianFY())}`
    : range === 'custom' && startDate && endDate
      ? `?start_date=${encodeURIComponent(startDate)}&end_date=${encodeURIComponent(endDate)}`
      : '';
  const { data: report } = useQuery({
    queryKey: ['analytics-summary', range, startDate, endDate],
    queryFn: () => apiFetch<any>(`/analytics/summary${query}`),
    enabled: range !== 'custom' || Boolean(startDate && endDate),
  });
  const { data: cards = [] } = useQuery({ queryKey: ['credit-cards'], queryFn: () => apiFetch<any[]>('/credit-cards') });

  const byCategory = (report?.categories || []).map((item: { name: string; value: number }) => ({ ...item, value: Number(item.value) }));
  const monthly = (report?.monthly || []).map((item: { month: string; income: number; expenses: number; investments: number }) => ({
    ...item, income: Number(item.income), expenses: Number(item.expenses), investments: Number(item.investments),
  }));

  const cardSpend = cards.map((c) => ({ name: c.card_name, outstanding: Number(c.outstanding_amount), available: Number(c.available_limit) }));
  const download = async (format: 'pdf' | 'xlsx') => {
    try {
      const response = await fetch(apiUrl(`/exports/expenses.${format}`), {
        headers: { Authorization: `Bearer ${getAccessToken()}` },
      });
      if (!response.ok) throw new Error(`Export failed (${response.status})`);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = `wealthpulse_expenses.${format}`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Export failed', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
        <h1 className="text-2xl font-bold">📊 Analytics & Reports</h1>
        <p className="text-sm text-slate-500">Real database-driven insights across expenses, credit cards, investments & net worth</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => download('pdf')}><Download className="w-4 h-4" /> PDF</Button>
          <Button variant="secondary" onClick={() => download('xlsx')}><FileSpreadsheet className="w-4 h-4" /> Excel</Button>
        </div>
      </div>

      <Card className="p-4 flex flex-wrap items-center gap-2">
        {([['12m', 'Last 12 months'], ['fy', `FY ${getCurrentIndianFY()}`], ['custom', 'Custom range']] as const).map(([key, label]) => (
          <button key={key} onClick={() => setRange(key)} className={`px-3 py-1.5 rounded-xl text-xs font-medium ${range === key ? 'bg-navy-700 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}>{label}</button>
        ))}
        {range === 'custom' && <>
          <input aria-label="Start date" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <span className="text-xs text-slate-500">to</span>
          <input aria-label="End date" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
        </>}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Monthly Income & Personal Expenses</h2>
          {!monthly.some((m: { income: number; expenses: number }) => m.income || m.expenses) ? (
            <EmptyState icon={<BarChart3 className="w-6 h-6" />} title="No income or expense data" description="Record transactions to see monthly trends." />
          ) : <div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthly}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.15} /><XAxis dataKey="month" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 11 }} />
            <Tooltip formatter={(v: number) => formatINR(v)} /><Bar dataKey="income" fill="#10b981" name="Income" /><Bar dataKey="expenses" fill="#ef4444" name="Personal expenses" />
          </BarChart></ResponsiveContainer></div>}
        </Card>
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Monthly Investment Contributions</h2>
          {!monthly.some((m: { investments: number }) => m.investments) ? (
            <EmptyState icon={<BarChart3 className="w-6 h-6" />} title="No investment contributions" description="Record investment purchases to see contribution trends." />
          ) : <div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthly}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.15} /><XAxis dataKey="month" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 11 }} />
            <Tooltip formatter={(v: number) => formatINR(v)} /><Bar dataKey="investments" fill="#2563eb" name="Contributions" />
          </BarChart></ResponsiveContainer></div>}
        </Card>
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Category-wise Personal Expenses</h2>
          {byCategory.length === 0 ? (
            <EmptyState icon={<BarChart3 className="w-6 h-6" />} title="No expense data" description="Record expenses to see category breakdowns." />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={byCategory} dataKey="value" nameKey="name" outerRadius={90}>
                    {byCategory.map((_: { name: string; value: number }, i: number) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v: number) => formatINR(v)} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Credit Card Utilization</h2>
          {cardSpend.length === 0 ? (
            <EmptyState icon={<BarChart3 className="w-6 h-6" />} title="No credit cards" description="Add credit cards to compare utilization." />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cardSpend}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(v: number) => formatINR(v)} />
                  <Bar dataKey="outstanding" fill="#f59e0b" name="Outstanding" />
                  <Bar dataKey="available" fill="#10b981" name="Available" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

export function ImportExportPage() {
  const { showToast } = useToast();
  const [file, setFile] = useState<File | null>(null);

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiFetch<{ imported: number; skipped_duplicates: number; skipped_invalid?: number }>('/imports/expenses-csv', {
        method: 'POST',
        body: fd,
      });
      showToast(`Imported ${res.imported}; skipped ${res.skipped_duplicates} duplicate(s) and ${res.skipped_invalid || 0} invalid row(s)`);
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : 'Import failed', 'error');
    }
  };

  const downloadCsv = async () => {
    const res = await fetch(apiUrl('/exports/expenses.csv'), {
      headers: { Authorization: `Bearer ${getAccessToken()}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'wealthpulse_expenses.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Import & Export</h1>
        <p className="text-sm text-slate-500">CSV/Statement import with automatic duplicate detection and report exports</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <h2 className="font-semibold">Import Expenses (CSV)</h2>
          <form onSubmit={handleImport} className="space-y-3">
            <input type="file" accept=".csv" onChange={(e) => setFile(e.target.files?.[0] || null)} className="block w-full text-sm" />
            <Button type="submit" disabled={!file}><Upload className="w-4 h-4" /> Import with Duplicate Check</Button>
          </form>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="font-semibold">Export Financial Reports</h2>
          <Button variant="secondary" onClick={downloadCsv}><Download className="w-4 h-4" /> Export Expenses CSV</Button>
        </Card>
      </div>
    </div>
  );
}
