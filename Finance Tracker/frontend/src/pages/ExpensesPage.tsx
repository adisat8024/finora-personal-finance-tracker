import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil, Plus, Receipt, Settings2, Trash2, Users } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { enqueueOfflineTransaction } from '../lib/offlineSync';
import { formatDateIST, formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';
import { useAuth } from '../context/AuthContext';

const EXPENSE_PRESETS: Record<string, string[]> = {
  Food: ['Restaurants', 'Roadside food', 'Groceries', 'Cafes', 'Snacks'],
  Travel: ['Rapido', 'Uber', 'Ola', 'Bus', 'Train', 'Fuel'],
  Other: ['Shopping', 'Entertainment', 'Bills', 'Health', 'Education', 'Personal', 'Miscellaneous'],
  PG: ['PG'],
};

const PAYMENT_METHOD_LABELS: Record<string, string> = {
  upi: 'UPI',
  bank_transfer: 'Bank Transfer',
  debit_card: 'Debit Card',
  credit_card: 'Credit Card',
  cash: 'Cash',
  lazypay: 'LazyPay',
  amazon_pay_wallet: 'Amazon Pay Wallet',
};

const BUILTIN_PAYMENT_METHODS = [
  { value: 'upi', label: 'UPI' },
  { value: 'bank_transfer', label: 'Bank Transfer' },
  { value: 'debit_card', label: 'Debit Card' },
  { value: 'credit_card', label: 'Credit Card' },
  { value: 'cash', label: 'Cash' },
  { value: 'wallet', label: 'Wallet' },
];

export function ExpensesPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const { user } = useAuth();
  const [showForm, setShowForm] = useState(false);
  const [editingExpense, setEditingExpense] = useState<any | null>(null);
  const [showOptionManager, setShowOptionManager] = useState(false);
  const [newOptionType, setNewOptionType] = useState<'expense_type' | 'category' | 'payment_method'>('expense_type');
  const [newOptionValue, setNewOptionValue] = useState('');
  const [newOptionParent, setNewOptionParent] = useState('Food');

  const [txDate, setTxDate] = useState(getTodayIST());
  const [totalPaid, setTotalPaid] = useState('');
  const [myShare, setMyShare] = useState('');
  const [description, setDescription] = useState('');
  const [expenseType, setExpenseType] = useState('Food');
  const [category, setCategory] = useState('Restaurants');
  const [paymentMethod, setPaymentMethod] = useState('upi');
  const [walletProvider, setWalletProvider] = useState('amazon_pay_wallet');
  const [bankId, setBankId] = useState('');
  const [cardId, setCardId] = useState('');
  const [remarks, setRemarks] = useState('');

  const { data: expenses = [] } = useQuery({
    queryKey: ['expenses'],
    queryFn: () => apiFetch<any[]>('/expenses'),
  });
  const { data: banks = [] } = useQuery({
    queryKey: ['bank-accounts'],
    queryFn: () => apiFetch<any[]>('/bank-accounts'),
  });
  const { data: cards = [] } = useQuery({
    queryKey: ['credit-cards'],
    queryFn: () => apiFetch<any[]>('/credit-cards'),
  });
  const { data: customOptions = [] } = useQuery({
    queryKey: ['expense-options'],
    queryFn: () => apiFetch<any[]>('/expenses/options'),
  });
  const { data: friends = [] } = useQuery({
    queryKey: ['friends'],
    queryFn: () => apiFetch<any[]>('/expenses/friends'),
  });

  const expenseTypes = Array.from(new Set([
    ...Object.keys(EXPENSE_PRESETS),
    ...customOptions.filter((option) => option.option_type === 'expense_type').map((option) => option.value),
  ]));
  const expenseCategories = Array.from(new Set([
    ...(EXPENSE_PRESETS[expenseType] || []),
    ...customOptions
      .filter((option) => option.option_type === 'category' && option.parent_value === expenseType)
      .map((option) => option.value),
  ]));
  const paymentMethods = [
    ...BUILTIN_PAYMENT_METHODS,
    ...customOptions
      .filter((option) => option.option_type === 'payment_method')
      .filter((option) => !BUILTIN_PAYMENT_METHODS.some((builtin) => builtin.value.toLowerCase() === option.value.toLowerCase()))
      .map((option) => ({ value: option.value, label: option.value })),
  ];

  const addOptionMutation = useMutation({
    mutationFn: (payload: { option_type: string; value: string; parent_value?: string }) =>
      apiFetch<any>('/expenses/options', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: (option: any) => {
      qc.invalidateQueries({ queryKey: ['expense-options'] });
      setNewOptionValue('');
      showToast(`${option.value} added`);
      if (option.option_type === 'expense_type') {
        setExpenseType(option.value);
        setCategory('');
      } else if (option.option_type === 'category' && option.parent_value === expenseType) {
        setCategory(option.value);
      } else if (option.option_type === 'payment_method') {
        setPaymentMethod(option.value);
      }
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const handleAddOption = (event: React.FormEvent) => {
    event.preventDefault();
    const value = newOptionValue.trim();
    if (!value) return;
    addOptionMutation.mutate({
      option_type: newOptionType,
      value,
      ...(newOptionType === 'category' ? { parent_value: newOptionParent } : {}),
    });
  };

  const createMutation = useMutation({
    mutationFn: async ({ id, payload }: { id?: number; payload: Record<string, unknown> }) => {
      if (!id && !navigator.onLine) {
        if (!user) throw new Error('Sign in again before saving an offline transaction');
        await enqueueOfflineTransaction({ endpoint: '/expenses', method: 'POST', payload, owner_user_id: user.id });
        return { offline: true };
      }
      try {
        return await apiFetch(id ? `/expenses/${id}` : '/expenses', { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) });
      } catch (error) {
        if (!id && error instanceof TypeError && user) {
          await enqueueOfflineTransaction({ endpoint: '/expenses', method: 'POST', payload, owner_user_id: user.id });
          return { offline: true };
        }
        throw error;
      }
    },
    onSuccess: (res: any, variables) => {
      if (res?.offline) {
        showToast('Saved offline — will sync automatically when online', 'success');
      } else {
        showToast(variables.id ? 'Expense updated' : 'Expense recorded');
        qc.invalidateQueries({ queryKey: ['expenses'] });
        qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
        qc.invalidateQueries({ queryKey: ['bank-accounts'] });
        qc.invalidateQueries({ queryKey: ['credit-cards'] });
      }
      setShowForm(false);
      setEditingExpense(null);
      setTotalPaid('');
      setDescription('');
      setMyShare('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => apiFetch(`/expenses/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      showToast('Expense deleted');
      qc.invalidateQueries({ queryKey: ['expenses'] });
      qc.invalidateQueries({ queryKey: ['friends'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['credit-cards'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const beginEdit = (expense: any) => {
    setEditingExpense(expense);
    setTxDate(expense.transaction_date);
    setTotalPaid(String(expense.total_amount_paid));
    setMyShare(String(expense.personal_expense));
    setDescription(expense.description);
    setExpenseType(expense.expense_type);
    setCategory(expense.category);
    setPaymentMethod(['lazypay', 'amazon_pay_wallet'].includes(expense.payment_method) ? 'wallet' : expense.payment_method);
    if (['lazypay', 'amazon_pay_wallet'].includes(expense.payment_method)) setWalletProvider(expense.payment_method);
    setBankId(expense.bank_account_id ? String(expense.bank_account_id) : '');
    setCardId(expense.credit_card_id ? String(expense.credit_card_id) : '');
    setRemarks(expense.remarks || '');
    setShowForm(true);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const total = Number(totalPaid);
    const personalShare = Number(myShare);
    if (!Number.isFinite(total) || !Number.isFinite(personalShare) || personalShare < 0 || personalShare > total) {
      showToast('My share must be between zero and the total amount paid', 'error');
      return;
    }
    const friendsShare = Math.round((total - personalShare) * 100) / 100;
    const payload = {
      transaction_date: txDate,
      total_amount_paid: total,
      description,
      expense_type: expenseType,
      category,
      payment_method: paymentMethod === 'wallet' ? walletProvider : paymentMethod,
      bank_account_id: paymentMethod !== 'credit_card' && paymentMethod !== 'wallet' && bankId ? Number(bankId) : null,
      credit_card_id: paymentMethod === 'credit_card' && cardId ? Number(cardId) : null,
      amount_spent_for_friends: friendsShare,
      personal_expense: personalShare,
      remarks: remarks || null,
    };
    createMutation.mutate({ id: editingExpense?.id, payload });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">🧾 Expense Management</h1>
          <p className="text-sm text-slate-500">Track spending, your share, payment methods, and recoveries</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setShowOptionManager(!showOptionManager)}>
            <Settings2 className="w-4 h-4" /> Manage Options
          </Button>
          <Button onClick={() => { setEditingExpense(null); setShowForm(!showForm); }}>
            <Plus className="w-4 h-4" /> Add Expense
          </Button>
        </div>
      </div>

      {showOptionManager && (
        <Card className="p-5">
          <div className="mb-4">
            <h2 className="text-base font-semibold">Manage Expense Options</h2>
            <p className="text-xs text-slate-500 mt-1">Add options here and they will be available in the expense form for your account.</p>
          </div>
          <form onSubmit={handleAddOption} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs font-medium mb-1">Option Type</label>
              <select value={newOptionType} onChange={(event) => setNewOptionType(event.target.value as typeof newOptionType)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                <option value="expense_type">Expense Type</option>
                <option value="category">Category</option>
                <option value="payment_method">Payment Method</option>
              </select>
            </div>
            {newOptionType === 'category' && (
              <div>
                <label className="block text-xs font-medium mb-1">For Expense Type</label>
                <select value={newOptionParent} onChange={(event) => setNewOptionParent(event.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                  {expenseTypes.map((type) => <option key={type} value={type}>{type}</option>)}
                </select>
              </div>
            )}
            <div>
              <label className="block text-xs font-medium mb-1">Name</label>
              <input type="text" value={newOptionValue} onChange={(event) => setNewOptionValue(event.target.value)} required maxLength={80} placeholder={newOptionType === 'category' ? 'e.g. PG Rent' : 'e.g. New option'} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <Button type="submit" disabled={addOptionMutation.isPending}>
              <Plus className="w-4 h-4" /> Add Option
            </Button>
          </form>
        </Card>
      )}

      {showForm && (
        <Card className="p-5">
          <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium mb-1">Date</label>
              <input type="date" value={txDate} onChange={(e) => setTxDate(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Total Amount Paid (₹)</label>
              <input type="number" step="0.01" min="0.01" value={totalPaid} onChange={(e) => setTotalPaid(e.target.value)} required placeholder="1200" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">My Share (₹)</label>
              <input type="number" step="0.01" min="0" max={totalPaid || undefined} value={myShare} onChange={(e) => setMyShare(e.target.value)} required placeholder="Your portion of the bill" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
              <p className="mt-1 text-xs text-slate-500">Others' share (calculated): {formatINR(Math.max(0, Number(totalPaid || 0) - Number(myShare || 0)))}</p>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Description</label>
              <input type="text" value={description} onChange={(e) => setDescription(e.target.value)} required placeholder="Dinner with friends" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Expense Type</label>
              <select
                value={expenseType}
                onChange={(e) => {
                  const t = e.target.value;
                  setExpenseType(t);
                  setCategory((EXPENSE_PRESETS[t] || [])[0] || customOptions.find((option) => option.option_type === 'category' && option.parent_value === t)?.value || '');
                }}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
              >
                {expenseTypes.map((k) => (
                  <option key={k} value={k}>{k}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Category</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                <option value="">Select category</option>
                {expenseCategories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Payment Method</label>
              <select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                {paymentMethods.map((method) => (
                  <option key={method.value} value={method.value}>{method.label}</option>
                ))}
              </select>
            </div>
            {paymentMethod === 'credit_card' ? (
              <div>
                <label className="block text-xs font-medium mb-1">Credit Card</label>
                <select value={cardId} onChange={(e) => setCardId(e.target.value)} required className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                  <option value="">Select card</option>
                  {cards.map((c) => (
                    <option key={c.id} value={c.id}>{c.bank_name} {c.card_name} (••{c.last_four_digits})</option>
                  ))}
                </select>
              </div>
            ) : paymentMethod === 'wallet' ? (
              <div>
                <label className="block text-xs font-medium mb-1">Wallet Provider</label>
                <select value={walletProvider} onChange={(e) => setWalletProvider(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                  <option value="amazon_pay_wallet">Amazon Pay</option>
                  <option value="lazypay">LazyPay</option>
                </select>
              </div>
            ) : (
              <div>
                <label className="block text-xs font-medium mb-1">Bank Account (optional for cash)</label>
                <select value={bankId} onChange={(e) => setBankId(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                  <option value="">None</option>
                  {banks.map((b) => (
                    <option key={b.id} value={b.id}>{b.bank_name} - {b.account_nickname}</option>
                  ))}
                </select>
              </div>
            )}
            <div>
              <label className="block text-xs font-medium mb-1">Remarks</label>
              <input type="text" value={remarks} onChange={(e) => setRemarks(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => { setShowForm(false); setEditingExpense(null); }}>Cancel</Button>
              <Button type="submit" disabled={createMutation.isPending}>{editingExpense ? 'Update Expense' : 'Save Expense'}</Button>
            </div>
          </form>
        </Card>
      )}

      {friends.length > 0 && (
        <Card className="p-4">
          <div className="flex items-center gap-2 mb-3 text-sm font-semibold">
            <Users className="w-4 h-4 text-navy-600" /> Friend-wise Pending Recoveries
          </div>
          <div className="flex flex-wrap gap-3">
            {friends.map((f) => (
              <div key={f.id} className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 text-xs">
                <span className="font-medium">{f.name}:</span>{' '}
                <span className="font-semibold text-amber-600">{formatINR(f.pending_recovery)}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {expenses.length === 0 ? (
        <EmptyState
          icon={<Receipt className="w-6 h-6" />}
          title="No expenses recorded"
          description="Tap 'Add Expense' to record your first transaction. Works offline too."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-slate-500">
                <tr>
                  <th className="p-3 text-left">Date</th>
                  <th className="p-3 text-left">Description</th>
                  <th className="p-3 text-left">Category</th>
                  <th className="p-3 text-left">Method</th>
                  <th className="p-3 text-right">Total Paid</th>
                  <th className="p-3 text-right">Personal</th>
                  <th className="p-3 text-right">Recoverable</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {expenses.map((ex) => (
                  <tr key={ex.id}>
                    <td className="p-3 whitespace-nowrap text-slate-500">{formatDateIST(ex.transaction_date)}</td>
                    <td className="p-3 font-medium">{ex.description}</td>
                    <td className="p-3"><Badge tone="info">{ex.category}</Badge></td>
                    <td className="p-3 text-xs text-slate-500">{PAYMENT_METHOD_LABELS[ex.payment_method] || ex.payment_method}</td>
                    <td className="p-3 text-right tabular-nums font-semibold">{formatINR(ex.total_amount_paid)}</td>
                    <td className="p-3 text-right tabular-nums text-emerald-600">{formatINR(ex.personal_expense)}</td>
                    <td className="p-3 text-right tabular-nums text-amber-600">{formatINR(ex.amount_recoverable)}</td>
                    <td className="p-3 text-right whitespace-nowrap">
                      <Button variant="ghost" className="px-2" aria-label={`Edit ${ex.description}`} onClick={() => beginEdit(ex)}><Pencil className="w-4 h-4" /></Button>
                      <Button variant="ghost" className="px-2 text-rose-600" aria-label={`Delete ${ex.description}`} disabled={deleteMutation.isPending} onClick={() => window.confirm('Delete this expense? Its linked balance entry will be reversed.') && deleteMutation.mutate(ex.id)}><Trash2 className="w-4 h-4" /></Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
