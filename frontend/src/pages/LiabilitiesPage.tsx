import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil, Plus, Trash2, Wallet } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { addMonthsToDate, formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

const formatLiabilityINR = (value: number | string | null | undefined) => formatINR(value, false);

export function LiabilitiesPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [showForm, setShowForm] = useState(false);
  const [editingLiability, setEditingLiability] = useState<any | null>(null);
  const [name, setName] = useState('');
  const [type, setType] = useState('regular_emi');
  const [provider, setProvider] = useState('');
  const [principal, setPrincipal] = useState('');
  const [purchaseAmount, setPurchaseAmount] = useState('');
  const [emi, setEmi] = useState('');
  const [totalPayable, setTotalPayable] = useState('');
  const [interestRate, setInterestRate] = useState('');
  const [gstTotal, setGstTotal] = useState('0');
  const [processingFee, setProcessingFee] = useState('0');
  const [dueDay, setDueDay] = useState('5');
  const [startDate, setStartDate] = useState(getTodayIST());
  const [tenure, setTenure] = useState('12');
  const [selectedLiability, setSelectedLiability] = useState<number | null>(null);
  const [paymentDate, setPaymentDate] = useState(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date()));
  const [bankAccountId, setBankAccountId] = useState('');
  const [principalComponent, setPrincipalComponent] = useState('');
  const [interestComponent, setInterestComponent] = useState('');
  const [gstComponent, setGstComponent] = useState('0');
  const [otherCharges, setOtherCharges] = useState('0');
  const [editingInstallment, setEditingInstallment] = useState<number | null>(null);

  const { data: liabilities = [] } = useQuery({
    queryKey: ['liabilities'],
    queryFn: () => apiFetch<any[]>('/liabilities'),
  });
  const { data: banks = [] } = useQuery({ queryKey: ['bank-accounts'], queryFn: () => apiFetch<any[]>('/bank-accounts') });
  const { data: installments = [] } = useQuery({
    queryKey: ['installments', selectedLiability],
    queryFn: () => apiFetch<any[]>(`/liabilities/${selectedLiability}/installments`),
    enabled: selectedLiability !== null,
  });

  const createMut = useMutation({
    mutationFn: ({ id, payload }: { id?: number; payload: any }) => apiFetch(id ? `/liabilities/${id}` : '/liabilities', { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) }),
    onSuccess: (_data, variables) => {
      showToast(variables.id ? 'Liability updated' : 'Liability added');
      qc.invalidateQueries({ queryKey: ['liabilities'] });
      setShowForm(false);
      setEditingLiability(null);
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });
  const paymentMut = useMutation({
    mutationFn: ({ liabilityId, installmentId, payload }: { liabilityId: number; installmentId?: number; payload: any }) => apiFetch(
      installmentId ? `/liabilities/${liabilityId}/installments/${installmentId}` : `/liabilities/${liabilityId}/pay`, {
      method: installmentId ? 'PUT' : 'POST', body: JSON.stringify(payload),
    }),
    onSuccess: (_data, variables) => {
      showToast(variables.installmentId ? 'EMI payment updated' : 'Liability payment recorded');
      setEditingInstallment(null);
      setPrincipalComponent(''); setInterestComponent(''); setGstComponent('0'); setOtherCharges('0');
      qc.invalidateQueries({ queryKey: ['liabilities'] });
      qc.invalidateQueries({ queryKey: ['installments', variables.liabilityId] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });
  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/liabilities/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      showToast('Liability archived; payment and bank history are retained');
      qc.invalidateQueries({ queryKey: ['liabilities'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });
  const deleteInstallmentMut = useMutation({
    mutationFn: ({ liabilityId, installmentId }: { liabilityId: number; installmentId: number }) => apiFetch(`/liabilities/${liabilityId}/installments/${installmentId}`, { method: 'DELETE' }),
    onSuccess: (_data, variables) => {
      showToast('EMI payment deleted; linked bank entry was reversed');
      setEditingInstallment(null);
      qc.invalidateQueries({ queryKey: ['liabilities'] });
      qc.invalidateQueries({ queryKey: ['installments', variables.liabilityId] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
    onError: (error: Error) => showToast(error.message, 'error'),
  });

  const beginEditLiability = (liability: any) => {
    setEditingInstallment(null);
    setEditingLiability(liability);
    setName(liability.liability_name);
    setType(liability.liability_type);
    setProvider(liability.provider);
    setPrincipal(String(liability.principal));
    setPurchaseAmount(String(liability.original_purchase_amount));
    setEmi(String(Math.round(Number(liability.monthly_emi))));
    setTotalPayable(String(liability.total_payable));
    setInterestRate(String(liability.interest_rate));
    setGstTotal(String(liability.gst_total));
    setProcessingFee(String(liability.processing_fee));
    setDueDay(String(liability.payment_due_day));
    setStartDate(liability.start_date);
    setTenure(String(liability.total_tenure));
    setShowForm(true);
  };

  const beginEditInstallment = (liabilityId: number, item: any) => {
    setSelectedLiability(liabilityId);
    setEditingInstallment(item.id);
    setPaymentDate(item.paid_date);
    setBankAccountId(item.bank_account_id ? String(item.bank_account_id) : '');
    setPrincipalComponent(String(item.principal_component));
    setInterestComponent(String(item.interest_component));
    setGstComponent(String(item.gst_component));
    setOtherCharges(String(item.other_charges));
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Liabilities & EMI Tracking</h1>
          <p className="text-sm text-slate-500">Loans, No-Cost EMIs, BNPL, principal vs interest & GST tracking</p>
        </div>
        <Button onClick={() => { setEditingLiability(null); setShowForm(!showForm); }}><Plus className="w-4 h-4" /> Add Liability</Button>
      </div>

      {showForm && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const p = Number(principal);
              const t = Number(tenure);
              const mEmi = Number(emi);
              const payload = {
                liability_name: name,
                liability_type: type,
                provider,
                original_purchase_amount: Number(purchaseAmount),
                principal: p,
                total_payable: Number(totalPayable),
                monthly_emi: mEmi,
                interest_rate: Number(interestRate || 0),
                gst_total: Number(gstTotal || 0),
                processing_fee: Number(processingFee || 0),
                total_tenure: t,
                start_date: startDate,
                end_date: addMonthsToDate(startDate, t),
                payment_due_day: Number(dueDay),
              };
              createMut.mutate({ id: editingLiability?.id, payload });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
          >
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Liability Name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select value={type} onChange={(e) => setType(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
              <option value="no_cost_emi">No-cost EMI</option>
              <option value="regular_emi">Regular EMI</option>
              <option value="bnpl">Buy Now Pay Later</option>
              <option value="personal_loan">Personal Loan</option>
              <option value="education_loan">Education Loan</option>
              <option value="vehicle_loan">Vehicle Loan</option>
              <option value="other">Other Loan</option>
            </select>
            <input value={provider} onChange={(e) => setProvider(e.target.value)} placeholder="Provider / Bank" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0.01" step="0.01" value={purchaseAmount} onChange={(e) => setPurchaseAmount(e.target.value)} placeholder="Original purchase amount (INR)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0.01" step="0.01" value={totalPayable} onChange={(e) => setTotalPayable(e.target.value)} placeholder="Total payable (INR)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" step="0.0001" value={interestRate} onChange={(e) => setInterestRate(e.target.value)} placeholder="Interest rate (% p.a.)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" step="0.01" value={gstTotal} onChange={(e) => setGstTotal(e.target.value)} placeholder="Total GST/charges (INR)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" step="0.01" value={processingFee} onChange={(e) => setProcessingFee(e.target.value)} placeholder="Processing fee (INR)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <label className="text-xs text-slate-500">Start date<input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm text-slate-900 dark:text-slate-100" /></label>
            <input type="number" min="1" max="28" value={dueDay} onChange={(e) => setDueDay(e.target.value)} placeholder="Payment due day" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" value={principal} onChange={(e) => setPrincipal(e.target.value)} placeholder="Principal (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="1" step="1" value={emi} onChange={(e) => setEmi(e.target.value)} placeholder="Monthly EMI (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" value={tenure} onChange={(e) => setTenure(e.target.value)} placeholder="Tenure (months)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => { setShowForm(false); setEditingLiability(null); }}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>{editingLiability ? 'Save Changes' : 'Save Liability'}</Button>
            </div>
          </form>
        </Card>
      )}

      {liabilities.length === 0 ? (
        <EmptyState icon={<Wallet className="w-6 h-6" />} title="No active liabilities" description="Track EMIs, loans, principal/interest/GST breakdowns, and prepayments." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {liabilities.map((l) => (
            <Card key={l.id} className="p-5 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-semibold">{l.liability_name}</h3>
                  <p className="text-xs text-slate-500">{l.provider} · {l.liability_type.replace('_', ' ')}</p>
                </div>
                <Badge tone={l.status === 'active' ? 'warning' : 'success'}>{l.status}</Badge>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div>
                  <span className="text-slate-500 block">Outstanding</span>
                  <span className="font-bold text-sm tabular-nums text-rose-600">{formatLiabilityINR(l.outstanding_principal)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Monthly EMI</span>
                  <span className="font-bold text-sm tabular-nums">{formatLiabilityINR(l.monthly_emi)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Installments</span>
                  <span className="font-semibold">{l.completed_installments} / {l.total_tenure}</span>
                </div>
              </div>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => beginEditLiability(l)}><Pencil className="w-4 h-4" /> Edit</Button>
                <Button variant="danger" disabled={deleteMut.isPending} onClick={() => window.confirm('Delete this liability? Its payment history is retained.') && deleteMut.mutate(l.id)}><Trash2 className="w-4 h-4" /> Delete</Button>
              </div>
              <Button variant="secondary" onClick={() => { setEditingInstallment(null); setSelectedLiability(selectedLiability === l.id ? null : l.id); }}>
                {selectedLiability === l.id ? 'Hide payment history' : 'Payments & history'}
              </Button>
              {selectedLiability === l.id && <div className="space-y-3 border-t border-slate-100 dark:border-slate-800 pt-3">
                {(l.status === 'active' || editingInstallment !== null) && <form onSubmit={(e) => {
                  e.preventDefault();
                  paymentMut.mutate({
                    liabilityId: l.id,
                    installmentId: editingInstallment ?? undefined,
                    payload: {
                      paid_date: paymentDate,
                      bank_account_id: bankAccountId ? Number(bankAccountId) : null,
                      principal_component: Number(principalComponent),
                      interest_component: Number(interestComponent || 0),
                      gst_component: Number(gstComponent || 0),
                      other_charges: Number(otherCharges || 0),
                    },
                  });
                }} className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <input aria-label="Payment date" type="date" value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <select aria-label="Pay from bank account" value={bankAccountId} onChange={(e) => setBankAccountId(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                    <option value="">No bank account linked</option>{banks.map((b) => <option key={b.id} value={b.id}>{b.account_nickname}</option>)}
                  </select>
                  <input aria-label="Principal paid" type="number" min="0" step="0.01" value={principalComponent} onChange={(e) => setPrincipalComponent(e.target.value)} placeholder="Principal" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Interest paid" type="number" min="0" step="0.01" value={interestComponent} onChange={(e) => setInterestComponent(e.target.value)} placeholder="Interest" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="GST paid" type="number" min="0" step="0.01" value={gstComponent} onChange={(e) => setGstComponent(e.target.value)} placeholder="GST / tax" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <input aria-label="Other charges" type="number" min="0" step="0.01" value={otherCharges} onChange={(e) => setOtherCharges(e.target.value)} placeholder="Other charges" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
                  <div className="sm:col-span-2 flex justify-end gap-2">
                    {editingInstallment !== null && <Button type="button" variant="secondary" onClick={() => setEditingInstallment(null)}>Cancel edit</Button>}
                    <Button type="submit" disabled={paymentMut.isPending}>{editingInstallment !== null ? 'Save EMI changes' : 'Record payment'}</Button>
                  </div>
                </form>}
                {installments.length === 0 ? <p className="text-xs text-slate-500">No payments recorded.</p> : installments.map((item) => (
                  <div key={item.id} className="flex justify-between gap-2 text-xs border-b border-slate-100 dark:border-slate-800 py-2"><span>{item.paid_date} · Principal {formatLiabilityINR(item.principal_component)} · Interest {formatLiabilityINR(item.interest_component)}</span><strong>{formatLiabilityINR(item.total_paid)}</strong><Button variant="ghost" className="px-1.5" aria-label="Edit EMI payment" onClick={() => beginEditInstallment(l.id, item)}><Pencil className="w-3.5 h-3.5" /></Button><Button variant="ghost" className="px-1.5 text-rose-600" aria-label="Delete EMI payment" disabled={deleteInstallmentMut.isPending} onClick={() => window.confirm('Delete this EMI payment and reverse its linked bank entry?') && deleteInstallmentMut.mutate({ liabilityId: l.id, installmentId: item.id })}><Trash2 className="w-3.5 h-3.5" /></Button></div>
                ))}
              </div>}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
