import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CreditCard as CardIcon, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatINR } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

export function CreditCardsPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [showForm, setShowForm] = useState(false);
  const [editingCard, setEditingCard] = useState<any | null>(null);
  const [showPoolForm, setShowPoolForm] = useState(false);
  const [poolName, setPoolName] = useState('');
  const [poolLimit, setPoolLimit] = useState('');
  const [bankName, setBankName] = useState('');
  const [cardName, setCardName] = useState('');
  const [lastFour, setLastFour] = useState('');
  const [limit, setLimit] = useState('');
  const [sharedId, setSharedId] = useState('');
  const [rewardMode, setRewardMode] = useState<'points' | 'cashback'>('points');
  const [actionCard, setActionCard] = useState<number | null>(null);
  const [action, setAction] = useState<'payment' | 'statement' | 'reward'>('payment');
  const [amount, setAmount] = useState('');
  const [statementAmount, setStatementAmount] = useState('');
  const [bankAccountId, setBankAccountId] = useState('');
  const [statementDate, setStatementDate] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [minimumDue, setMinimumDue] = useState('');
  const [rewardType, setRewardType] = useState<'earned' | 'redeemed' | 'expired'>('earned');
  const [points, setPoints] = useState('');
  const [redemptionKind, setRedemptionKind] = useState<'coupon' | 'cashback' | 'other'>('coupon');
  const [rewardDescription, setRewardDescription] = useState('');
  const [cashbackAmount, setCashbackAmount] = useState('');
  const [eventDate, setEventDate] = useState(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date()));

  const { data: cards = [] } = useQuery({ queryKey: ['credit-cards'], queryFn: () => apiFetch<any[]>('/credit-cards') });
  const { data: pools = [] } = useQuery({ queryKey: ['shared-limits'], queryFn: () => apiFetch<any[]>('/shared-limits') });
  const { data: banks = [] } = useQuery({ queryKey: ['bank-accounts'], queryFn: () => apiFetch<any[]>('/bank-accounts') });

  const createMut = useMutation({
    mutationFn: ({ id, payload }: { id?: number; payload: any }) => apiFetch(id ? `/credit-cards/${id}` : '/credit-cards', { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) }),
    onSuccess: (_data, variables) => {
      showToast(variables.id ? 'Credit card updated' : 'Credit card added');
      qc.invalidateQueries({ queryKey: ['credit-cards'] });
      setShowForm(false);
      setEditingCard(null);
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });
  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/credit-cards/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      showToast('Credit card archived; statements and history are retained');
      qc.invalidateQueries({ queryKey: ['credit-cards'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });
  const beginEditCard = (card: any) => {
    setEditingCard(card);
    setBankName(card.bank_name);
    setCardName(card.card_name);
    setLastFour(card.last_four_digits);
    setLimit(String(card.credit_limit));
    setSharedId(card.shared_limit_id ? String(card.shared_limit_id) : '');
    setRewardMode(card.reward_mode || 'points');
    setShowForm(true);
  };
  const poolMut = useMutation({
    mutationFn: () => apiFetch('/shared-limits', { method: 'POST', body: JSON.stringify({ group_name: poolName, total_limit: Number(poolLimit) }) }),
    onSuccess: () => {
      showToast('Shared credit limit added');
      setPoolName('');
      setPoolLimit('');
      setShowPoolForm(false);
      qc.invalidateQueries({ queryKey: ['shared-limits'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const submitCardAction = async (e: React.FormEvent, card: any) => {
    e.preventDefault();
    try {
      if (action === 'payment') {
        await apiFetch(`/credit-cards/${card.id}/pay`, { method: 'POST', body: JSON.stringify({
          bank_account_id: Number(bankAccountId), amount_paid: Number(amount), payment_date: eventDate,
        }) });
      } else if (action === 'statement') {
        await apiFetch(`/credit-cards/${card.id}/statements`, { method: 'POST', body: JSON.stringify({
          statement_date: statementDate, payment_due_date: dueDate, statement_amount: Number(statementAmount),
          minimum_amount_due: Number(minimumDue), total_amount_due: Number(amount),
        }) });
      } else {
        await apiFetch(`/credit-cards/${card.id}/rewards`, { method: 'POST', body: JSON.stringify(card.reward_mode === 'cashback' ? {
          event_date: eventDate, event_type: 'cashback', points: 0, cashback_amount: Number(cashbackAmount), bank_account_id: Number(bankAccountId), description: rewardDescription,
        } : {
          event_date: eventDate, event_type: rewardType, points: Number(points), description: rewardDescription || (rewardType === 'earned' ? 'Reward points earned' : ''), redemption_kind: rewardType === 'redeemed' ? redemptionKind : null, cashback_amount: rewardType === 'redeemed' && redemptionKind === 'cashback' ? Number(cashbackAmount) : null, bank_account_id: rewardType === 'redeemed' && redemptionKind === 'cashback' ? Number(bankAccountId) : null,
        }) });
      }
      showToast(action === 'payment' ? 'Bill payment recorded' : action === 'statement' ? 'Statement added' : card.reward_mode === 'cashback' || (rewardType === 'redeemed' && redemptionKind === 'cashback') ? 'Cashback credited to bank account' : 'Reward activity recorded');
      setAmount('');
      setStatementAmount('');
      setPoints('');
      setCashbackAmount('');
      setRewardDescription('');
      setBankAccountId('');
      setActionCard(null);
      qc.invalidateQueries({ queryKey: ['credit-cards'] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Could not save card activity', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">💳 Credit Card Management</h1>
          <p className="text-sm text-slate-500">Per-card utilization, shared credit limits, billing & reward points</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => setShowPoolForm(!showPoolForm)}>Add shared limit</Button>
          <Button onClick={() => { setEditingCard(null); setRewardMode('points'); setShowForm(!showForm); }}><Plus className="w-4 h-4" /> Add Card</Button>
        </div>
      </div>

      {showPoolForm && <Card className="p-4"><form onSubmit={(e) => { e.preventDefault(); poolMut.mutate(); }} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <input aria-label="Shared limit name" value={poolName} onChange={(e) => setPoolName(e.target.value)} placeholder="Group name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
        <input aria-label="Shared total limit" type="number" min="0.01" step="0.01" value={poolLimit} onChange={(e) => setPoolLimit(e.target.value)} placeholder="Combined limit (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
        <Button type="submit" disabled={poolMut.isPending}>Save shared limit</Button>
      </form></Card>}

      {showForm && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const payload = {
                bank_name: bankName,
                card_name: cardName,
                last_four_digits: lastFour,
                credit_limit: Number(limit),
                shared_limit_id: sharedId ? Number(sharedId) : null,
                reward_mode: rewardMode,
              };
              createMut.mutate({ id: editingCard?.id, payload });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4"
          >
            <input value={bankName} onChange={(e) => setBankName(e.target.value)} placeholder="Bank (e.g. HDFC)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input value={cardName} onChange={(e) => setCardName(e.target.value)} placeholder="Card Name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input value={lastFour} onChange={(e) => setLastFour(e.target.value)} placeholder="Last 4 digits" maxLength={4} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" value={limit} onChange={(e) => setLimit(e.target.value)} placeholder="Credit Limit (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select aria-label="Card reward type" value={rewardMode} onChange={(e) => setRewardMode(e.target.value as 'points' | 'cashback')} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="points">Reward Points</option><option value="cashback">Direct Cashback</option></select>
            <select value={sharedId} onChange={(e) => setSharedId(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
              <option value="">Independent Limit</option>
              {pools.map((p) => (
                <option key={p.id} value={p.id}>Shared: {p.group_name}</option>
              ))}
            </select>
            <div className="sm:col-span-2 lg:col-span-5 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => { setShowForm(false); setEditingCard(null); }}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>{editingCard ? 'Save Changes' : 'Save Card'}</Button>
            </div>
          </form>
        </Card>
      )}

      {cards.length === 0 ? (
        <EmptyState icon={<CardIcon className="w-6 h-6" />} title="No credit cards added" description="Track credit limits, shared pools, statements, and reward points." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {cards.map((c) => (
            <Card key={c.id} className="p-5 space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs text-slate-500">{c.bank_name}</p>
                  <h3 className="font-semibold text-base">{c.card_name} ••{c.last_four_digits}</h3>
                </div>
                <Badge tone={Number(c.utilization_pct) > 30 ? 'warning' : 'success'}>
                  {Number(c.utilization_pct).toFixed(1)}% used
                </Badge>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className={`h-full rounded-full ${Number(c.utilization_pct) > 30 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                  style={{ width: `${Math.min(100, Number(c.utilization_pct))}%` }}
                />
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-slate-500 block">Outstanding</span>
                  <span className="font-bold text-base tabular-nums text-rose-600">{formatINR(c.outstanding_amount)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">{c.shared_limit_id ? 'Shared Available Limit' : 'Available Limit'}</span>
                  <span className="font-bold text-base tabular-nums text-emerald-600">{formatINR(c.available_limit)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Due Day</span>
                  <span className="font-medium">{c.due_day}th of month</span>
                </div>
                <div>
                  <span className="text-slate-500 block">{c.reward_mode === 'cashback' ? 'Cashback credited' : 'Reward Points'}</span>
                  <span className="font-medium">{c.reward_mode === 'cashback' ? formatINR(c.cashback_earned) : `${c.reward_points.toLocaleString('en-IN')} pts`}</span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => beginEditCard(c)}><Pencil className="w-4 h-4" /> Edit</Button>
                <Button variant="danger" disabled={deleteMut.isPending} onClick={() => window.confirm('Archive this card? You must pay off its outstanding balance first. Card history will be retained.') && deleteMut.mutate(c.id)}><Trash2 className="w-4 h-4" /> Delete</Button>
                {(['payment', 'statement', 'reward'] as const).map((kind) => (
                  <Button key={kind} variant="secondary" onClick={() => { setActionCard(actionCard === c.id && action === kind ? null : c.id); setAction(kind); }}>
                    {kind === 'payment' ? 'Pay bill' : kind === 'statement' ? 'Add statement' : 'Rewards'}
                  </Button>
                ))}
              </div>
              {actionCard === c.id && <form onSubmit={(e) => submitCardAction(e, c)} className="grid grid-cols-1 sm:grid-cols-2 gap-2 border-t border-slate-100 dark:border-slate-800 pt-3">
                {action === 'payment' && <>
                  <input aria-label="Payment amount" type="number" min="0.01" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount paid (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <select aria-label="Payment bank account" value={bankAccountId} onChange={(e) => setBankAccountId(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                    <option value="">Pay from bank account</option>{banks.map((b) => <option key={b.id} value={b.id}>{b.account_nickname} · {b.bank_name}</option>)}
                  </select>
                  <input aria-label="Payment date" type="date" value={eventDate} onChange={(e) => setEventDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                </>}
                {action === 'statement' && <>
                  <input aria-label="Statement date" type="date" value={statementDate} onChange={(e) => setStatementDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Payment due date" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Statement amount" type="number" min="0" step="0.01" value={statementAmount} onChange={(e) => setStatementAmount(e.target.value)} placeholder="Statement amount (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Total due" type="number" min="0" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Total due (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Minimum due" type="number" min="0" step="0.01" value={minimumDue} onChange={(e) => setMinimumDue(e.target.value)} placeholder="Minimum due (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                </>}
                {action === 'reward' && <>
                  <input aria-label="Reward date" type="date" value={eventDate} onChange={(e) => setEventDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  {c.reward_mode === 'cashback' ? <>
                    <input aria-label="Cashback amount" type="number" min="0.01" step="0.01" value={cashbackAmount} onChange={(e) => setCashbackAmount(e.target.value)} placeholder="Cashback amount (INR)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                    <select aria-label="Cashback bank account" value={bankAccountId} onChange={(e) => setBankAccountId(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="">Credit to bank account</option>{banks.map((b) => <option key={b.id} value={b.id}>{b.account_nickname} · {b.bank_name}</option>)}</select>
                    <input aria-label="Cashback description" value={rewardDescription} onChange={(e) => setRewardDescription(e.target.value)} placeholder="Cashback description" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  </> : <>
                    <select aria-label="Reward event" value={rewardType} onChange={(e) => setRewardType(e.target.value as typeof rewardType)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="earned">Earned</option><option value="redeemed">Redeemed</option><option value="expired">Expired</option></select>
                    <input aria-label="Reward points" type="number" min="1" step="1" value={points} onChange={(e) => setPoints(e.target.value)} placeholder="Points" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                    {rewardType === 'redeemed' && <>
                      <select aria-label="Points redemption reward type" value={redemptionKind} onChange={(e) => setRedemptionKind(e.target.value as typeof redemptionKind)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="coupon">Coupon / voucher</option><option value="cashback">Cashback to bank</option><option value="other">Other benefit</option></select>
                      {redemptionKind === 'cashback' && <><input aria-label="Points cashback amount" type="number" min="0.01" step="0.01" value={cashbackAmount} onChange={(e) => setCashbackAmount(e.target.value)} placeholder="Cashback amount (INR)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /><select aria-label="Cashback bank account" value={bankAccountId} onChange={(e) => setBankAccountId(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="">Credit to bank account</option>{banks.map((b) => <option key={b.id} value={b.id}>{b.account_nickname} · {b.bank_name}</option>)}</select></>}
                      <input aria-label="Redemption details" value={rewardDescription} onChange={(e) => setRewardDescription(e.target.value)} placeholder={redemptionKind === 'coupon' ? 'Coupon / voucher received' : redemptionKind === 'cashback' ? 'Cashback details' : 'Benefit received'} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                    </>}
                  </>}
                </>}
                <div className="sm:col-span-2 flex justify-end gap-2">
                  <Button type="button" variant="secondary" onClick={() => setActionCard(null)}>Cancel</Button>
                  <Button type="submit">Save</Button>
                </div>
              </form>}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
