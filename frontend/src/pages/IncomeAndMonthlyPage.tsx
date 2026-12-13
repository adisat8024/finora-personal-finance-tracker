import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { HandCoins, Layers, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatDateIST, formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

export function IncomePage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [showForm, setShowForm] = useState(false);
  const [editingIncome, setEditingIncome] = useState<any | null>(null);
  const [incomeType, setIncomeType] = useState('salary');
  const [source, setSource] = useState('');
  const [amount, setAmount] = useState('');
  const [tds, setTds] = useState('0');
  const [incomeDate, setIncomeDate] = useState(getTodayIST());
  const [status, setStatus] = useState('received');
  const [bankId, setBankId] = useState('');

  const { data: incomes = [] } = useQuery({ queryKey: ['income'], queryFn: () => apiFetch<any[]>('/income') });
  const { data: banks = [] } = useQuery({ queryKey: ['bank-accounts'], queryFn: () => apiFetch<any[]>('/bank-accounts') });

  const mut = useMutation({
    mutationFn: ({ id, payload }: { id?: number; payload: any }) => apiFetch(id ? `/income/${id}` : '/income', { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) }),
    onSuccess: (_data, variables) => {
      showToast(variables.id ? 'Income updated' : 'Income recorded');
      qc.invalidateQueries({ queryKey: ['income'] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setShowForm(false);
      setEditingIncome(null);
      setSource('');
      setAmount('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/income/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      showToast('Income deleted');
      qc.invalidateQueries({ queryKey: ['income'] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const beginEditIncome = (income: any) => {
    setEditingIncome(income);
    setIncomeType(income.income_type);
    setSource(income.source);
    setAmount(String(income.amount));
    setTds(String(income.tds));
    setIncomeDate(income.income_date);
    setStatus(income.status);
    setBankId(income.bank_account_id ? String(income.bank_account_id) : '');
    setShowForm(true);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">💰 Income & Other Income</h1>
          <p className="text-sm text-slate-500">Track salary, interest, dividends, and expected vs received income</p>
        </div>
        <Button onClick={() => setShowForm(!showForm)}><Plus className="w-4 h-4" /> Add Income</Button>
      </div>

      {showForm && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const payload = {
                income_type: incomeType,
                source,
                amount: Number(amount),
                tds: Number(tds || 0),
                income_date: incomeDate,
                status,
                bank_account_id: bankId ? Number(bankId) : null,
              };
              mut.mutate({ id: editingIncome?.id, payload });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
          >
            <div>
              <label className="block text-xs font-medium mb-1">Type</label>
              <select value={incomeType} onChange={(e) => setIncomeType(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                <option value="salary">Salary</option>
                <option value="bank_interest">Bank Interest</option>
                <option value="stock_dividend">Stock Dividend</option>
                <option value="bond_interest">Bond Interest</option>
                <option value="fd_interest">FD Interest</option>
                <option value="rd_interest">RD Interest</option>
                <option value="other">Other Income</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Source</label>
              <input value={source} onChange={(e) => setSource(e.target.value)} required placeholder="Employer / Bank / Stock" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Gross Amount (₹)</label>
              <input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">TDS (₹)</label>
              <input type="number" step="0.01" value={tds} onChange={(e) => setTds(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Date</label>
              <input type="date" value={incomeDate} onChange={(e) => setIncomeDate(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Status</label>
              <select value={status} onChange={(e) => setStatus(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                <option value="received">Received</option>
                <option value="expected">Expected</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Credit Bank Account</label>
              <select value={bankId} onChange={(e) => setBankId(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                <option value="">None</option>
                {banks.map((b) => (
                  <option key={b.id} value={b.id}>{b.bank_name} - {b.account_nickname}</option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => { setShowForm(false); setEditingIncome(null); }}>Cancel</Button>
              <Button type="submit" disabled={mut.isPending}>{editingIncome ? 'Update Income' : 'Save Income'}</Button>
            </div>
          </form>
        </Card>
      )}

      {incomes.length === 0 ? (
        <EmptyState icon={<HandCoins className="w-6 h-6" />} title="No income records" description="Record your salary, interest, and dividends here." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-slate-500">
              <tr>
                <th className="p-3 text-left">Date</th>
                <th className="p-3 text-left">Type</th>
                <th className="p-3 text-left">Source</th>
                <th className="p-3 text-left">Status</th>
                <th className="p-3 text-right">Amount</th>
                <th className="p-3 text-right">TDS</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {incomes.map((i) => (
                <tr key={i.id}>
                  <td className="p-3 text-slate-500">{formatDateIST(i.income_date)}</td>
                  <td className="p-3 capitalize">{i.income_type.replace('_', ' ')}</td>
                  <td className="p-3 font-medium">{i.source}</td>
                  <td className="p-3"><Badge tone={i.status === 'received' ? 'success' : 'warning'}>{i.status}</Badge></td>
                  <td className="p-3 text-right font-semibold tabular-nums text-emerald-600">{formatINR(i.amount)}</td>
                  <td className="p-3 text-right tabular-nums text-slate-500">{formatINR(i.tds)}</td>
                  <td className="p-3 text-right whitespace-nowrap">
                    <Button variant="ghost" className="px-2" aria-label={`Edit income from ${i.source}`} onClick={() => beginEditIncome(i)}><Pencil className="w-4 h-4" /></Button>
                    <Button variant="ghost" className="px-2 text-rose-600" aria-label={`Delete income from ${i.source}`} disabled={deleteMut.isPending} onClick={() => window.confirm('Delete this income record and reverse its linked bank credit?') && deleteMut.mutate(i.id)}><Trash2 className="w-4 h-4" /></Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function MonthlySummaryPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [monthKey, setMonthKey] = useState(getTodayIST().slice(0, 7));
  const [salary, setSalary] = useState('');
  const [totalExpenses, setTotalExpenses] = useState('');
  const [additionalIncome, setAdditionalIncome] = useState('0');
  const [remarks, setRemarks] = useState('');

  const { data: summaries = [] } = useQuery({
    queryKey: ['monthly-summary'],
    queryFn: () => apiFetch<any[]>('/monthly-summary'),
  });

  const mut = useMutation({
    mutationFn: (payload: any) => apiFetch('/monthly-summary', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Monthly summary saved');
      qc.invalidateQueries({ queryKey: ['monthly-summary'] });
      setSalary('');
      setTotalExpenses('');
      setRemarks('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Monthly Financial Summary</h1>
        <p className="text-sm text-slate-500">Manual monthly salary, expenses, and additional income log</p>
      </div>

      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            mut.mutate({
              month_key: monthKey,
              salary: Number(salary),
              total_expenses: Number(totalExpenses),
              additional_income: Number(additionalIncome || 0),
              remarks: remarks || null,
            });
          }}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4"
        >
          <div>
            <label className="block text-xs font-medium mb-1">Month</label>
            <input type="month" value={monthKey} onChange={(e) => setMonthKey(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Salary (₹)</label>
            <input type="number" step="0.01" min="0" value={salary} onChange={(e) => setSalary(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Total Expenses (₹)</label>
            <input type="number" step="0.01" min="0" value={totalExpenses} onChange={(e) => setTotalExpenses(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Additional Income (₹)</label>
            <input type="number" step="0.01" min="0" value={additionalIncome} onChange={(e) => setAdditionalIncome(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div className="flex items-end">
            <Button type="submit" className="w-full">Save Entry</Button>
          </div>
        </form>
      </Card>

      {summaries.length === 0 ? (
        <EmptyState icon={<Layers className="w-6 h-6" />} title="No monthly entries" description="Add your monthly salary and total expenses above." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-slate-500">
              <tr>
                <th className="p-3 text-left">Month</th>
                <th className="p-3 text-left">FY</th>
                <th className="p-3 text-right">Salary</th>
                <th className="p-3 text-right">Total Expenses</th>
                <th className="p-3 text-right">Additional Income</th>
                <th className="p-3 text-left">Remarks</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {summaries.map((s) => (
                <tr key={s.id}>
                  <td className="p-3 font-semibold">{s.month_key}</td>
                  <td className="p-3 text-slate-500">{s.financial_year}</td>
                  <td className="p-3 text-right tabular-nums">{formatINR(s.salary)}</td>
                  <td className="p-3 text-right tabular-nums">{formatINR(s.total_expenses)}</td>
                  <td className="p-3 text-right tabular-nums">{formatINR(s.additional_income)}</td>
                  <td className="p-3 text-slate-500">{s.remarks || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
