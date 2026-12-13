import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Landmark, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatINR } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

export function BankAccountsPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [showForm, setShowForm] = useState(false);
  const [editingAccount, setEditingAccount] = useState<any | null>(null);
  const [bankName, setBankName] = useState('');
  const [nickname, setNickname] = useState('');
  const [accType, setAccType] = useState('savings');
  const [openingBalance, setOpeningBalance] = useState('0');
  const [selectedAccountId, setSelectedAccountId] = useState<number | null>(null);
  const [adjustedBalance, setAdjustedBalance] = useState('');
  const [adjustmentDate, setAdjustmentDate] = useState(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date()));
  const [adjustmentReason, setAdjustmentReason] = useState('');

  const { data: accounts = [] } = useQuery({
    queryKey: ['bank-accounts'],
    queryFn: () => apiFetch<any[]>('/bank-accounts'),
  });
  const { data: transactions = [] } = useQuery({
    queryKey: ['bank-transactions', selectedAccountId],
    queryFn: () => apiFetch<any[]>(`/bank-accounts/${selectedAccountId}/transactions`),
    enabled: selectedAccountId !== null,
  });

  const createMut = useMutation({
    mutationFn: ({ id, payload }: { id?: number; payload: any }) => apiFetch(id ? `/bank-accounts/${id}` : '/bank-accounts', { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) }),
    onSuccess: (_data, variables) => {
      showToast(variables.id ? 'Bank account updated' : 'Bank account added');
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      setShowForm(false);
      setEditingAccount(null);
      setBankName('');
      setNickname('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/bank-accounts/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      showToast('Bank account archived; its transaction history is retained');
      setSelectedAccountId(null);
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const beginEditAccount = (account: any) => {
    setEditingAccount(account);
    setBankName(account.bank_name);
    setNickname(account.account_nickname);
    setAccType(account.account_type);
    setShowForm(true);
  };

  const adjustmentMut = useMutation({
    mutationFn: () => apiFetch(`/bank-accounts/${selectedAccountId}/adjust`, {
      method: 'POST',
      body: JSON.stringify({ new_balance: Number(adjustedBalance), adjustment_date: adjustmentDate, reason: adjustmentReason }),
    }),
    onSuccess: () => {
      showToast('Balance reconciliation saved with an audit record');
      setAdjustmentReason('');
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['bank-transactions', selectedAccountId] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const totalBalance = accounts.reduce((sum, a) => sum + Number(a.current_balance || 0), 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">🏦 Bank Accounts</h1>
          <p className="text-sm text-slate-500">Total Liquid Bank Balance: <span className="font-semibold text-slate-900 dark:text-white">{formatINR(totalBalance)}</span></p>
        </div>
        <Button onClick={() => { setEditingAccount(null); setShowForm(!showForm); }}><Plus className="w-4 h-4" /> Add Bank Account</Button>
      </div>

      {showForm && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const payload = {
                bank_name: bankName,
                account_nickname: nickname,
                account_type: accType,
                opening_balance: Number(openingBalance || 0),
                is_emergency_accessible: true,
              };
              createMut.mutate({ id: editingAccount?.id, payload });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
          >
            <input value={bankName} onChange={(e) => setBankName(e.target.value)} placeholder="Bank Name (e.g. HDFC)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input value={nickname} onChange={(e) => setNickname(e.target.value)} placeholder="Nickname (e.g. Salary)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select value={accType} onChange={(e) => setAccType(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
              <option value="savings">Savings</option>
              <option value="salary">Salary</option>
              <option value="current">Current</option>
              <option value="liquid">Liquid</option>
            </select>
            {!editingAccount && <input type="number" step="0.01" value={openingBalance} onChange={(e) => setOpeningBalance(e.target.value)} placeholder="Opening Balance" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />}
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => { setShowForm(false); setEditingAccount(null); }}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>{editingAccount ? 'Save Changes' : 'Create Account'}</Button>
            </div>
          </form>
        </Card>
      )}

      {accounts.length === 0 ? (
        <EmptyState icon={<Landmark className="w-6 h-6" />} title="No bank accounts yet" description="Add your bank accounts to track balances, credits, debits, and interest." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {accounts.map((acc) => (
            <Card key={acc.id} className="p-5 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-semibold text-base">{acc.bank_name}</h3>
                  <p className="text-xs text-slate-500">{acc.account_nickname}</p>
                </div>
                <Badge tone="info">{acc.account_type}</Badge>
              </div>
              <p className="text-2xl font-bold tabular-nums">{formatINR(acc.current_balance)}</p>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => beginEditAccount(acc)}><Pencil className="w-4 h-4" /> Edit</Button>
                <Button variant="danger" disabled={deleteMut.isPending} onClick={() => window.confirm('Archive this bank account? Transaction history will remain available.') && deleteMut.mutate(acc.id)}><Trash2 className="w-4 h-4" /> Delete</Button>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
                <div>
                  <span className="text-slate-500 block">Credits</span>
                  <span className="font-semibold text-emerald-600 tabular-nums">{formatINR(acc.total_credits)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Debits</span>
                  <span className="font-semibold text-rose-600 tabular-nums">{formatINR(acc.total_debits)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Interest</span>
                  <span className="font-semibold tabular-nums">{formatINR(acc.interest_received)}</span>
                </div>
              </div>
              <Button variant="secondary" onClick={() => {
                setSelectedAccountId(selectedAccountId === acc.id ? null : acc.id);
                setAdjustedBalance(String(acc.current_balance));
              }}>{selectedAccountId === acc.id ? 'Hide account activity' : 'History & reconcile'}</Button>
              {selectedAccountId === acc.id && <div className="space-y-3 border-t border-slate-100 dark:border-slate-800 pt-3">
                <form onSubmit={(e) => { e.preventDefault(); adjustmentMut.mutate(); }} className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <input aria-label="Reconciled balance" type="number" step="0.01" value={adjustedBalance} onChange={(e) => setAdjustedBalance(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Adjustment date" type="date" value={adjustmentDate} onChange={(e) => setAdjustmentDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Adjustment reason" value={adjustmentReason} onChange={(e) => setAdjustmentReason(e.target.value)} placeholder="Reason for reconciliation" minLength={2} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <Button type="submit" disabled={adjustmentMut.isPending}>Reconcile balance</Button>
                </form>
                <div className="max-h-52 overflow-auto">
                  {transactions.length === 0 ? <p className="text-xs text-slate-500">No account transactions recorded yet.</p> : transactions.map((tx) => (
                    <div key={tx.id} className="flex justify-between gap-3 border-b border-slate-100 dark:border-slate-800 py-2 text-xs">
                      <span>{tx.transaction_date} · {tx.description}</span>
                      <span className={tx.direction === 'credit' ? 'text-emerald-600' : 'text-rose-600'}>{tx.direction === 'credit' ? '+' : '−'}{formatINR(tx.amount)}</span>
                    </div>
                  ))}
                </div>
              </div>}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
