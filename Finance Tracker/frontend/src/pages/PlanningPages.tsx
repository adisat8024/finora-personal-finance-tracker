import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, Check, Plus, ShieldAlert, Target } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatDateIST, formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

const formatPlanningINR = (value: number | string | null | undefined) => formatINR(value, false);

export function BudgetsPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [monthKey, setMonthKey] = useState(getTodayIST().slice(0, 7));
  const [category, setCategory] = useState('ALL');
  const [planned, setPlanned] = useState('');

  const { data: budgets = [] } = useQuery({
    queryKey: ['budgets', monthKey],
    queryFn: () => apiFetch<any[]>(`/budgets?month_key=${monthKey}`),
  });

  const mut = useMutation({
    mutationFn: (payload: any) => apiFetch('/budgets', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Budget saved');
      qc.invalidateQueries({ queryKey: ['budgets'] });
      setPlanned('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Budget Management</h1>
        <p className="text-sm text-slate-500">Monthly and category-wise spending limits with real-time utilization</p>
      </div>

      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            mut.mutate({ month_key: monthKey, category, planned_amount: Number(planned) });
          }}
          className="grid grid-cols-1 sm:grid-cols-4 gap-3"
        >
          <input type="month" value={monthKey} onChange={(e) => setMonthKey(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Category (or ALL)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <input type="number" step="1" value={planned} onChange={(e) => setPlanned(e.target.value)} placeholder="Planned Amount (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <Button type="submit"><Plus className="w-4 h-4" /> Set Budget</Button>
        </form>
      </Card>

      {budgets.length === 0 ? (
        <EmptyState icon={<Target className="w-6 h-6" />} title="No budgets for this month" description="Set a monthly or category budget above." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {budgets.map((b) => (
            <Card key={b.id} className="p-5 space-y-3">
              <div className="flex justify-between items-center">
                <h3 className="font-semibold">{b.category === 'ALL' ? 'Overall Monthly Budget' : b.category}</h3>
                <Badge tone={b.exceeded ? 'danger' : 'success'}>{Math.round(Number(b.utilization_pct))}%</Badge>
              </div>
              <div className="w-full h-2.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div className={`h-full ${b.exceeded ? 'bg-rose-500' : 'bg-emerald-500'}`} style={{ width: `${Math.min(100, Number(b.utilization_pct))}%` }} />
              </div>
              <div className="flex justify-between text-xs text-slate-500">
                <span>Actual: {formatPlanningINR(b.actual_amount)}</span>
                <span>Planned: {formatPlanningINR(b.planned_amount)}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function GoalsAndEmergencyPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [name, setName] = useState('');
  const [target, setTarget] = useState('');
  const [targetDate, setTargetDate] = useState('');

  const { data: goals = [] } = useQuery({ queryKey: ['goals'], queryFn: () => apiFetch<any[]>('/goals') });
  const { data: emergency } = useQuery({ queryKey: ['emergency-fund'], queryFn: () => apiFetch<any>('/emergency-fund') });

  const mut = useMutation({
    mutationFn: (payload: any) => apiFetch('/goals', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Goal created');
      qc.invalidateQueries({ queryKey: ['goals'] });
      setName('');
      setTarget('');
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">🎯 Financial Goals & 🛡️ Emergency Fund</h1>
        <p className="text-sm text-slate-500">Liquidity tiers strictly exclude NPS, locked ELSS, and returned bond principal</p>
      </div>

      {emergency && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <Card className="p-5">
            <p className="text-xs text-slate-500">1. Immediately Accessible</p>
            <p className="text-xl font-bold text-emerald-600 tabular-nums mt-1">{formatPlanningINR(emergency.breakdown.immediately_accessible)}</p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-slate-500">2. Accessible Within 2 Days</p>
            <p className="text-xl font-bold text-blue-600 tabular-nums mt-1">{formatPlanningINR(emergency.breakdown.within_two_days)}</p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-slate-500">3. Not Immediately Accessible</p>
            <p className="text-xl font-bold text-slate-600 dark:text-slate-300 tabular-nums mt-1">{formatPlanningINR(emergency.breakdown.not_immediately_accessible)}</p>
          </Card>
        </div>
      )}

      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            mut.mutate({ name, target_amount: Number(target), target_date: targetDate });
          }}
          className="grid grid-cols-1 sm:grid-cols-4 gap-3"
        >
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Goal Name (e.g. Emergency Fund)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <input type="number" step="1" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Target (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <input type="date" value={targetDate} onChange={(e) => setTargetDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <Button type="submit"><Plus className="w-4 h-4" /> Add Goal</Button>
        </form>
      </Card>

      {goals.length === 0 ? (
        <EmptyState icon={<ShieldAlert className="w-6 h-6" />} title="No financial goals yet" description="Create goals for your emergency fund, house, car, or retirement." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {goals.map((g) => {
            const pct = g.target_amount > 0 ? Math.min(100, (Number(g.current_amount) / Number(g.target_amount)) * 100) : 0;
            return (
              <Card key={g.id} className="p-5 space-y-2">
                <div className="flex justify-between"><h3 className="font-semibold">{g.name}</h3><Badge>{Math.round(pct)}%</Badge></div>
                <p className="text-xs text-slate-500">Target: {formatPlanningINR(g.target_amount)} by {formatDateIST(g.target_date)}</p>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function RecurringAndCalendarPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date());
  const [title, setTitle] = useState('');
  const [kind, setKind] = useState('subscription');
  const [amount, setAmount] = useState('');
  const [frequency, setFrequency] = useState('monthly');
  const [startDate, setStartDate] = useState(today);
  const [nextDueDate, setNextDueDate] = useState(today);
  const [paymentSource, setPaymentSource] = useState('');
  const { data: recurring = [] } = useQuery({ queryKey: ['recurring'], queryFn: () => apiFetch<any[]>('/recurring') });
  const { data: calendar = [] } = useQuery({ queryKey: ['calendar'], queryFn: () => apiFetch<any[]>('/calendar') });
  const { data: banks = [] } = useQuery({ queryKey: ['bank-accounts'], queryFn: () => apiFetch<any[]>('/bank-accounts') });
  const { data: cards = [] } = useQuery({ queryKey: ['credit-cards'], queryFn: () => apiFetch<any[]>('/credit-cards') });

  const createMut = useMutation({
    mutationFn: () => {
      const [sourceType, sourceId] = paymentSource.split(':');
      return apiFetch('/recurring', {
        method: 'POST',
        body: JSON.stringify({
          title, tx_kind: kind, amount, frequency, start_date: startDate, next_due_date: nextDueDate,
          bank_account_id: sourceType === 'bank' ? Number(sourceId) : null,
          credit_card_id: sourceType === 'card' ? Number(sourceId) : null,
        }),
      });
    },
    onSuccess: () => {
      showToast('Recurring transaction added');
      setTitle('');
      setAmount('');
      qc.invalidateQueries({ queryKey: ['recurring'] });
      qc.invalidateQueries({ queryKey: ['calendar'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const confirmMut = useMutation({
    mutationFn: (id: number) =>
      apiFetch(`/recurring/${id}/confirm?paid_date=${new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date())}`, { method: 'POST' }),
    onSuccess: () => {
      showToast('Payment confirmed');
      qc.invalidateQueries({ queryKey: ['recurring'] });
      qc.invalidateQueries({ queryKey: ['calendar'] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Recurring Transactions & Financial Calendar</h1>
        <p className="text-sm text-slate-500">SIPs, EMIs, rent, and maturity reminders (requires confirmation before marking paid)</p>
      </div>

      <Card className="p-5">
        <h2 className="font-semibold mb-3">Add a recurring payment</h2>
        <form onSubmit={(e) => { e.preventDefault(); createMut.mutate(); }} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input aria-label="Title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <select aria-label="Type" value={kind} onChange={(e) => setKind(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
            {['sip', 'rd', 'nps', 'emi', 'rent', 'subscription', 'utility'].map((item) => <option key={item} value={item}>{item.toUpperCase()}</option>)}
          </select>
          <input aria-label="Amount" type="number" min="1" step="1" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <select aria-label="Frequency" value={frequency} onChange={(e) => setFrequency(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
            {['weekly', 'monthly', 'quarterly', 'yearly'].map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <label className="text-xs text-slate-500">Starts<input aria-label="Start date" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm text-slate-900 dark:text-slate-100" /></label>
          <label className="text-xs text-slate-500">Next due<input aria-label="Next due date" type="date" value={nextDueDate} onChange={(e) => setNextDueDate(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm text-slate-900 dark:text-slate-100" /></label>
          <select aria-label="Payment account" value={paymentSource} onChange={(e) => setPaymentSource(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
            <option value="">Choose payment account</option>
            {banks.map((bank) => <option key={`bank-${bank.id}`} value={`bank:${bank.id}`}>Bank · {bank.account_nickname}</option>)}
            {cards.map((card) => <option key={`card-${card.id}`} value={`card:${card.id}`}>Card · {card.card_name}</option>)}
          </select>
          <Button type="submit" disabled={createMut.isPending}><Plus className="w-4 h-4" /> Add recurring</Button>
        </form>
      </Card>

      {calendar.length === 0 && recurring.length === 0 ? (
        <EmptyState icon={<Calendar className="w-6 h-6" />} title="No upcoming calendar events" description="Recurring SIPs, EMIs, and bond/FD maturities will appear here." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {recurring.map((r) => (
            <Card key={r.id} className="p-4 flex items-center justify-between gap-3">
              <div>
                <p className="font-semibold text-sm">{r.title}</p>
                <p className="text-xs text-slate-500">Next due: {formatDateIST(r.next_due_date)} · {formatPlanningINR(r.amount)}</p>
              </div>
              <Button variant="secondary" disabled={r.next_due_date > today} onClick={() => confirmMut.mutate(r.id)}>
                <Check className="w-4 h-4" /> Confirm Paid
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
