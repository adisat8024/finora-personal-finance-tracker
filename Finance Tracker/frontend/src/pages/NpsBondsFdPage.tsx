import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Landmark, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatDateIST, formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

export function NpsBondsFdPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [tab, setTab] = useState<'nps' | 'bonds' | 'fd' | 'rd' | 'other'>('nps');

  const { data: nps = [] } = useQuery({ queryKey: ['nps'], queryFn: () => apiFetch<any[]>('/investments/nps') });
  const { data: bonds = [] } = useQuery({ queryKey: ['bonds'], queryFn: () => apiFetch<any[]>('/investments/bonds') });
  const { data: fds = [] } = useQuery({ queryKey: ['fds'], queryFn: () => apiFetch<any[]>('/investments/fixed-deposits') });
  const { data: rds = [] } = useQuery({ queryKey: ['rds'], queryFn: () => apiFetch<any[]>('/investments/recurring-deposits') });
  const { data: others = [] } = useQuery({ queryKey: ['other-inv'], queryFn: () => apiFetch<any[]>('/investments/other') });
  const { data: npsSchemes = [] } = useQuery({ queryKey: ['nps-schemes'], queryFn: () => apiFetch<any[]>('/investments/nps/schemes'), staleTime: 24 * 60 * 60 * 1000 });
  const { data: banks = [] } = useQuery({ queryKey: ['bank-accounts'], queryFn: () => apiFetch<any[]>('/bank-accounts') });

  const [showAddNps, setShowAddNps] = useState(false);
  const [newNpsSchemeSearch, setNewNpsSchemeSearch] = useState('');
  const [newNpsSchemeCode, setNewNpsSchemeCode] = useState('');
  const [newPran, setNewPran] = useState('');
  const [newTier, setNewTier] = useState('Tier I');
  const [newPfm, setNewPfm] = useState('');
  const [newEquity, setNewEquity] = useState('50');
  const [newCorporateDebt, setNewCorporateDebt] = useState('30');
  const [newGovtSec, setNewGovtSec] = useState('20');
  const [newCorpus, setNewCorpus] = useState('0');
  const [npsSchemeSearchById, setNpsSchemeSearchById] = useState<Record<number, string>>({});
  const [showAddBond, setShowAddBond] = useState(false);
  const [bondName, setBondName] = useState('');
  const [issuer, setIssuer] = useState('');
  const [principal, setPrincipal] = useState('');
  const [rate, setRate] = useState('');
  const [maturity, setMaturity] = useState('');
  const [showAddFd, setShowAddFd] = useState(false);
  const [fdBank, setFdBank] = useState('');
  const [fdNumber, setFdNumber] = useState('');
  const [fdPrincipal, setFdPrincipal] = useState('');
  const [fdRate, setFdRate] = useState('');
  const [fdStart, setFdStart] = useState(getTodayIST());
  const [fdMaturityDate, setFdMaturityDate] = useState('');
  const [fdMaturityAmount, setFdMaturityAmount] = useState('');
  const [fdTaxSaver, setFdTaxSaver] = useState(false);
  const [fdBankAccountId, setFdBankAccountId] = useState('');
  const [showAddRd, setShowAddRd] = useState(false);
  const [rdBank, setRdBank] = useState('');
  const [rdInstallment, setRdInstallment] = useState('');
  const [rdRate, setRdRate] = useState('');
  const [rdStart, setRdStart] = useState(getTodayIST());
  const [rdMaturityDate, setRdMaturityDate] = useState('');
  const [rdDeposited, setRdDeposited] = useState('0');
  const [rdValue, setRdValue] = useState('0');
  const [showAddOther, setShowAddOther] = useState(false);
  const [otherClass, setOtherClass] = useState('ppf');
  const [otherName, setOtherName] = useState('');
  const [otherInvested, setOtherInvested] = useState('');
  const [otherValue, setOtherValue] = useState('');
  const [otherLiquidity, setOtherLiquidity] = useState('not_immediate');
  const [otherMaturity, setOtherMaturity] = useState('');
  const [otherNotes, setOtherNotes] = useState('');
  const [otherRate, setOtherRate] = useState('7.1');
  const [otherUnits, setOtherUnits] = useState('');
  const [otherUnitPrice, setOtherUnitPrice] = useState('');
  const [otherKarat, setOtherKarat] = useState('24');
  const [etfSearch, setEtfSearch] = useState('');
  const [etfSymbol, setEtfSymbol] = useState('');
  const [etfSearchTerm, setEtfSearchTerm] = useState('');
  useEffect(() => { const timer = window.setTimeout(() => setEtfSearchTerm(etfSearch.trim()), 250); return () => window.clearTimeout(timer); }, [etfSearch]);
  const { data: etfOptions = [], isFetching: etfsSearching } = useQuery({ queryKey: ['etf-search', etfSearchTerm], queryFn: () => apiFetch<any[]>(`/investments/etfs/symbols?q=${encodeURIComponent(etfSearchTerm)}`), enabled: showAddOther && otherClass === 'etf' && etfSearchTerm.length > 0, staleTime: 12 * 60 * 60 * 1000 });

  const addBondMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/bonds', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Bond added');
      qc.invalidateQueries({ queryKey: ['bonds'] });
      setShowAddBond(false);
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const addFdMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/fixed-deposits', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Fixed deposit added'); qc.invalidateQueries({ queryKey: ['fds'] }); qc.invalidateQueries({ queryKey: ['bank-accounts'] }); setShowAddFd(false); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const addRdMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/recurring-deposits', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Recurring deposit added'); qc.invalidateQueries({ queryKey: ['rds'] }); setShowAddRd(false); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const addOtherMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/other', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Investment added'); qc.invalidateQueries({ queryKey: ['other-inv'] }); setShowAddOther(false); }, onError: (e: Error) => showToast(e.message, 'error'),
  });

  const addNpsMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/nps', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('NPS account added'); qc.invalidateQueries({ queryKey: ['nps'] }); setShowAddNps(false); setNewNpsSchemeSearch(''); setNewNpsSchemeCode(''); },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const npsWithdrawalMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/nps/${id}/contributions`, { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('NPS withdrawal recorded'); qc.invalidateQueries({ queryKey: ['nps'] }); qc.invalidateQueries({ queryKey: ['bank-accounts'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const npsEditMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/nps/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('NPS account updated'); qc.invalidateQueries({ queryKey: ['nps'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const npsDeleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/investments/nps/${id}`, { method: 'DELETE' }),
    onSuccess: () => { showToast('NPS account archived'); qc.invalidateQueries({ queryKey: ['nps'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const bondRepayMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/bonds/${id}/repay-principal`, { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Bond principal sale/repayment recorded'); qc.invalidateQueries({ queryKey: ['bonds'] }); qc.invalidateQueries({ queryKey: ['bank-accounts'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const bondEditMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/bonds/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Bond updated'); qc.invalidateQueries({ queryKey: ['bonds'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const bondDeleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/investments/bonds/${id}`, { method: 'DELETE' }),
    onSuccess: () => { showToast('Bond archived'); qc.invalidateQueries({ queryKey: ['bonds'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const dailyRefreshMut = useMutation({
    mutationFn: () => apiFetch<any>('/investments/market-data/refresh', { method: 'POST' }),
    onSuccess: (r) => { showToast(`Daily prices: ${r.stocks_updated} stocks, ${r.etfs_updated || 0} ETFs, ${r.gold_updated || 0} gold holdings, ${r.mutual_funds_updated} mutual funds, ${r.nps_updated} NPS${r.provider_errors?.length ? ` · Unavailable: ${r.provider_errors.join(', ')}` : ''}`); qc.invalidateQueries({ queryKey: ['stocks'] }); qc.invalidateQueries({ queryKey: ['mutual-funds'] }); qc.invalidateQueries({ queryKey: ['nps'] }); qc.invalidateQueries({ queryKey: ['other-inv'] }); },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">NPS, Bonds, FD, RD & Other Assets</h1>
          <p className="text-sm text-slate-500">Fixed income, retirement corpus, and liquidity-classified holdings</p>
        </div>
        {tab === 'nps' && <Button onClick={() => setShowAddNps(!showAddNps)}><Plus className="w-4 h-4" /> Add NPS Account</Button>}
        {tab === 'bonds' && (
          <Button onClick={() => setShowAddBond(!showAddBond)}><Plus className="w-4 h-4" /> Add Bond</Button>
        )}
        {tab === 'fd' && <Button onClick={() => setShowAddFd(!showAddFd)}><Plus className="w-4 h-4" /> Add Fixed Deposit</Button>}
        {tab === 'rd' && <Button onClick={() => setShowAddRd(!showAddRd)}><Plus className="w-4 h-4" /> Add Recurring Deposit</Button>}
        {tab === 'other' && <Button onClick={() => setShowAddOther(!showAddOther)}><Plus className="w-4 h-4" /> Add PPF / ETF / Gold</Button>}
        <Button variant="secondary" disabled={dailyRefreshMut.isPending} onClick={() => dailyRefreshMut.mutate()}><RefreshCw className="w-4 h-4" /> Refresh Daily Prices</Button>
      </div>

      <div className="flex flex-wrap gap-2">
        {([
          ['nps', 'NPS Tier I & II'],
          ['bonds', 'Bonds'],
          ['fd', 'Fixed Deposits'],
          ['rd', 'Recurring Deposits'],
          ['other', 'PPF / ETF / Gold'],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`px-3.5 py-2 rounded-xl text-xs font-medium ${
              tab === key
                ? 'bg-navy-700 text-white dark:bg-blue-600'
                : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {npsSchemes.length > 0 && <datalist id="nps-scheme-options">{npsSchemes.map((scheme: any) => <option key={scheme.scheme_code} value={scheme.scheme_code} label={scheme.scheme_name} />)}</datalist>}

      {tab === 'nps' && showAddNps && (
        <Card className="p-5">
          <form onSubmit={(e) => {
            e.preventDefault();
            const allocationTotal = Number(newEquity) + Number(newCorporateDebt) + Number(newGovtSec);
            if (!npsSchemes.some((scheme: any) => scheme.scheme_code === newNpsSchemeCode)) {
              showToast('Choose an NPS scheme from the suggestions', 'error');
              return;
            }
            if (Math.abs(allocationTotal - 100) > 0.001) {
              showToast('NPS allocation percentages must total 100', 'error');
              return;
            }
            addNpsMut.mutate({
              pran_last_four: newPran, tier: newTier, pension_fund_manager: newPfm,
              equity_pct: Number(newEquity), corporate_debt_pct: Number(newCorporateDebt),
              govt_sec_pct: Number(newGovtSec), current_corpus: Number(newCorpus),
              nps_scheme_code: newNpsSchemeCode,
            });
          }} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <h2 className="sm:col-span-2 lg:col-span-4 font-semibold">Add NPS account and select its scheme</h2>
            <input value={newPfm} onChange={(e) => setNewPfm(e.target.value)} placeholder="Pension Fund Manager" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select value={newTier} onChange={(e) => setNewTier(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option>Tier I</option><option>Tier II</option></select>
            <input value={newPran} onChange={(e) => setNewPran(e.target.value)} placeholder="PRAN last 4 digits" minLength={4} maxLength={4} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" step="1" value={newCorpus} onChange={(e) => setNewCorpus(e.target.value)} placeholder="Current Corpus (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" max="100" step="0.01" value={newEquity} onChange={(e) => setNewEquity(e.target.value)} placeholder="Equity %" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" max="100" step="0.01" value={newCorporateDebt} onChange={(e) => setNewCorporateDebt(e.target.value)} placeholder="Corporate Debt %" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" max="100" step="0.01" value={newGovtSec} onChange={(e) => setNewGovtSec(e.target.value)} placeholder="Government Securities %" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <div className="lg:col-span-4">
              <input list="nps-scheme-options" value={newNpsSchemeSearch} onChange={(e) => {
                const value = e.target.value;
                setNewNpsSchemeSearch(value);
                const selected = npsSchemes.find((scheme: any) => scheme.scheme_code === value);
                setNewNpsSchemeCode(selected?.scheme_code || '');
              }} placeholder="Search and select NPS scheme name or code" required autoComplete="off" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setShowAddNps(false)}>Cancel</Button>
              <Button type="submit" disabled={addNpsMut.isPending}>Save NPS Account</Button>
            </div>
          </form>
        </Card>
      )}

      {tab === 'bonds' && showAddBond && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addBondMut.mutate({
                bond_name: bondName,
                issuer,
                principal: Number(principal),
                interest_rate: Number(rate),
                purchase_date: getTodayIST(),
                maturity_date: maturity,
                interest_frequency: 'annual',
              });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3"
          >
            <input value={bondName} onChange={(e) => setBondName(e.target.value)} placeholder="Bond Name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input value={issuer} onChange={(e) => setIssuer(e.target.value)} placeholder="Issuer" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" value={principal} onChange={(e) => setPrincipal(e.target.value)} placeholder="Principal (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" step="0.01" value={rate} onChange={(e) => setRate(e.target.value)} placeholder="Interest %" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="date" value={maturity} onChange={(e) => setMaturity(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <div className="sm:col-span-2 lg:col-span-5 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setShowAddBond(false)}>Cancel</Button>
              <Button type="submit">Save Bond</Button>
            </div>
          </form>
        </Card>
      )}

      {tab === 'fd' && showAddFd && (
        <Card className="p-5">
          <form onSubmit={(e) => { e.preventDefault(); addFdMut.mutate({ bank_name: fdBank, fd_number: fdNumber || null, principal: Number(fdPrincipal), interest_rate: Number(fdRate), start_date: fdStart, maturity_date: fdMaturityDate, maturity_amount: Number(fdMaturityAmount), is_tax_saver: fdTaxSaver, bank_account_id: fdBankAccountId ? Number(fdBankAccountId) : null }); }} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <h2 className="sm:col-span-2 lg:col-span-4 font-semibold">Add Fixed Deposit</h2>
            <input value={fdBank} onChange={(e) => setFdBank(e.target.value)} placeholder="Bank / financial institution" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input value={fdNumber} onChange={(e) => setFdNumber(e.target.value)} placeholder="FD number (optional)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0.01" step="0.01" value={fdPrincipal} onChange={(e) => setFdPrincipal(e.target.value)} placeholder="Principal (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0.01" step="0.01" value={fdRate} onChange={(e) => setFdRate(e.target.value)} placeholder="Interest rate (% p.a.)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <label className="text-xs text-slate-500">Start date<input type="date" value={fdStart} onChange={(e) => setFdStart(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs text-slate-500">Maturity date<input type="date" value={fdMaturityDate} onChange={(e) => setFdMaturityDate(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /></label>
            <input type="number" min="0.01" step="0.01" value={fdMaturityAmount} onChange={(e) => setFdMaturityAmount(e.target.value)} placeholder="Maturity amount (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select value={fdBankAccountId} onChange={(e) => setFdBankAccountId(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="">Linked bank account (optional)</option>{banks.map((b: any) => <option key={b.id} value={b.id}>{b.bank_name} · {b.account_nickname}</option>)}</select>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={fdTaxSaver} onChange={(e) => setFdTaxSaver(e.target.checked)} /> Tax saver FD</label>
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2"><Button type="button" variant="secondary" onClick={() => setShowAddFd(false)}>Cancel</Button><Button type="submit" disabled={addFdMut.isPending}>Save Fixed Deposit</Button></div>
          </form>
        </Card>
      )}

      {tab === 'rd' && showAddRd && (
        <Card className="p-5">
          <form onSubmit={(e) => { e.preventDefault(); addRdMut.mutate({ bank_name: rdBank, monthly_installment: Number(rdInstallment), interest_rate: Number(rdRate), start_date: rdStart, maturity_date: rdMaturityDate, total_deposited: Number(rdDeposited), current_value: Number(rdValue) }); }} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <h2 className="sm:col-span-2 lg:col-span-4 font-semibold">Add Recurring Deposit</h2>
            <input value={rdBank} onChange={(e) => setRdBank(e.target.value)} placeholder="Bank / financial institution" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0.01" step="0.01" value={rdInstallment} onChange={(e) => setRdInstallment(e.target.value)} placeholder="Monthly installment (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0.01" step="0.01" value={rdRate} onChange={(e) => setRdRate(e.target.value)} placeholder="Interest rate (% p.a.)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <label className="text-xs text-slate-500">Start date<input type="date" value={rdStart} onChange={(e) => setRdStart(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs text-slate-500">Maturity date<input type="date" value={rdMaturityDate} onChange={(e) => setRdMaturityDate(e.target.value)} required className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /></label>
            <input type="number" min="0" step="0.01" value={rdDeposited} onChange={(e) => setRdDeposited(e.target.value)} placeholder="Total deposited so far (₹)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" min="0" step="0.01" value={rdValue} onChange={(e) => setRdValue(e.target.value)} placeholder="Current value (₹)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2"><Button type="button" variant="secondary" onClick={() => setShowAddRd(false)}>Cancel</Button><Button type="submit" disabled={addRdMut.isPending}>Save Recurring Deposit</Button></div>
          </form>
        </Card>
      )}

      {tab === 'other' && showAddOther && (
        <Card className="p-5">
          <form onSubmit={(e) => { e.preventDefault(); const traded = otherClass === 'etf' || otherClass === 'gold'; addOtherMut.mutate({ asset_class: otherClass, name: otherClass === 'etf' ? otherName : otherClass === 'gold' ? `${otherKarat}K Gold` : otherName, symbol: otherClass === 'etf' ? etfSymbol : null, units: traded ? Number(otherUnits) : null, unit_price: traded ? Number(otherUnitPrice) : null, gold_karat: otherClass === 'gold' ? Number(otherKarat) : null, interest_rate: otherClass === 'ppf' ? Number(otherRate) : null, invested_amount: traded ? Number(otherUnits) * Number(otherUnitPrice) : Number(otherInvested), current_value: traded ? Number(otherUnits) * Number(otherUnitPrice) : Number(otherValue), liquidity_tier: otherLiquidity, maturity_date: otherMaturity || null, notes: otherNotes || null }); }} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <h2 className="sm:col-span-2 lg:col-span-4 font-semibold">Add asset details</h2>
            <select value={otherClass} onChange={(e) => setOtherClass(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="ppf">PPF</option><option value="etf">ETF</option><option value="gold">Gold</option><option value="other">Other</option></select>
            {otherClass === 'etf' && <div><input list="nse-etf-symbols" value={etfSearch} onChange={(e) => { const value = e.target.value; setEtfSearch(value); const selected = etfOptions.find((option: any) => option.symbol === value.toUpperCase()); if (selected) { setEtfSymbol(selected.symbol); setOtherName(selected.company_name); } else setEtfSymbol(''); }} placeholder="Search ETF name or symbol" required autoComplete="off" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /><datalist id="nse-etf-symbols">{etfOptions.map((option: any) => <option key={option.symbol} value={option.symbol} label={option.company_name} />)}</datalist>{etfsSearching && <span className="text-[10px] text-slate-500">Searching NSE ETFs...</span>}</div>}
            {(otherClass === 'etf' || otherClass === 'gold') && <><input type="number" min="0.0001" step="0.0001" value={otherUnits} onChange={(e) => setOtherUnits(e.target.value)} placeholder={otherClass === 'gold' ? 'Weight (grams)' : 'Units (whole ETF units)'} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /><input type="number" min="0.01" step="0.01" value={otherUnitPrice} onChange={(e) => setOtherUnitPrice(e.target.value)} placeholder={otherClass === 'gold' ? 'Purchase price per gram (INR)' : 'Purchase price per unit (INR)'} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /></>}
            {(otherClass === 'ppf' || otherClass === 'other') && <input value={otherName} onChange={(e) => setOtherName(e.target.value)} placeholder={otherClass === 'ppf' ? 'PPF account name' : 'Investment name'} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />}
            {otherClass === 'ppf' && <input type="number" min="0" max="100" step="0.01" value={otherRate} onChange={(e) => setOtherRate(e.target.value)} placeholder="Interest rate (% p.a.)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />}
            {otherClass === 'gold' && <select value={otherKarat} onChange={(e) => setOtherKarat(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="24">24K gold</option><option value="22">22K gold</option><option value="18">18K gold</option></select>}
            {otherClass === 'etf' && <p className="sm:col-span-2 lg:col-span-4 text-xs text-slate-500">The refresh uses the latest available NSE daily closing price, not an intraday quote.</p>}
            {otherClass === 'gold' && <p className="sm:col-span-2 lg:col-span-4 text-xs text-slate-500">Daily India market estimate per gram; jewellery making charges and seller premiums are excluded. Prices from <a className="underline" href="https://goldprice.earth/api" target="_blank" rel="noreferrer">GoldPrice.Earth</a>.</p>}
            {(otherClass === 'ppf' || otherClass === 'other') && <input type="number" min="0" step="0.01" value={otherInvested} onChange={(e) => setOtherInvested(e.target.value)} placeholder={otherClass === 'ppf' ? 'Total deposited (INR)' : 'Invested amount (INR)'} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />}
            {(otherClass === 'ppf' || otherClass === 'other') && <input type="number" min="0" step="0.01" value={otherValue} onChange={(e) => setOtherValue(e.target.value)} placeholder={otherClass === 'ppf' ? 'Current PPF balance (INR)' : 'Current value (INR)'} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />}
            <select value={otherLiquidity} onChange={(e) => setOtherLiquidity(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"><option value="immediate">Immediately accessible</option><option value="within_two_days">Accessible within 2 days</option><option value="not_immediate">Not immediately accessible</option></select>
            <label className="text-xs text-slate-500">Maturity date (optional)<input type="date" value={otherMaturity} onChange={(e) => setOtherMaturity(e.target.value)} className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" /></label>
            <input value={otherNotes} onChange={(e) => setOtherNotes(e.target.value)} placeholder="Notes (optional)" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2"><Button type="button" variant="secondary" onClick={() => setShowAddOther(false)}>Cancel</Button><Button type="submit" disabled={addOtherMut.isPending}>Save Investment</Button></div>
          </form>
        </Card>
      )}

      {tab === 'nps' && (nps.length === 0 ? (
        <EmptyState icon={<Landmark className="w-6 h-6" />} title="No NPS accounts" description="NPS balances are strictly excluded from emergency-accessible funds." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {nps.map((n) => (
            <Card key={n.id} className="p-5 space-y-2">
              <div className="flex justify-between">
                <h3 className="font-semibold">{n.tier} · {n.pension_fund_manager}</h3>
                <Badge tone="info">PRAN ••{n.pran_last_four}</Badge>
              </div>
              <p className="text-2xl font-bold tabular-nums">{formatINR(n.current_corpus)}</p>
              <p className="text-xs text-slate-500">NPS NAV {n.current_nav ?? '—'} · Date {n.nav_date ? new Date(`${n.nav_date}T00:00:00`).toLocaleDateString('en-IN') : 'Link a scheme to track daily NAV'} · NPSNAV data from public NPS Trust/Protean disclosures</p>
              <p className="text-xs text-slate-500">Allocation: E {n.equity_pct}% · C {n.corporate_debt_pct}% · G {n.govt_sec_pct}%</p>
              <label className="block text-xs text-slate-500">Search and select the NPS scheme used to track daily NAV
                <input list="nps-scheme-options" value={npsSchemeSearchById[n.id] ?? n.nps_scheme_code ?? ''} onChange={(e) => {
                  const value = e.target.value;
                  setNpsSchemeSearchById((current) => ({ ...current, [n.id]: value }));
                  const selected = npsSchemes.find((scheme: any) => scheme.scheme_code === value);
                  if (selected && selected.scheme_code !== n.nps_scheme_code) npsEditMut.mutate({ id: n.id, payload: { pension_fund_manager: n.pension_fund_manager, equity_pct: Number(n.equity_pct), corporate_debt_pct: Number(n.corporate_debt_pct), govt_sec_pct: Number(n.govt_sec_pct), nps_scheme_code: selected.scheme_code } });
                }} placeholder="Search NPS scheme name or code" autoComplete="off" className="mt-1 w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
              </label>
              <div className="flex justify-end gap-3 border-t border-slate-100 dark:border-slate-800 pt-2">
                <button onClick={() => {
                  const amount = window.prompt(`Withdrawal amount (available corpus ${formatINR(n.current_corpus)}):`);
                  if (!amount) return;
                  const bankId = window.prompt('Bank account ID to receive funds (optional; leave blank to skip):', '');
                  npsWithdrawalMut.mutate({ id: n.id, payload: { tx_type: 'withdrawal', contribution_date: getTodayIST(), employee_amount: Number(amount), employer_amount: 0, bank_account_id: bankId ? Number(bankId) : null } });
                }} className="text-xs text-emerald-700 dark:text-emerald-400 hover:underline">Withdraw / Sell</button>
                <button onClick={() => {
                  const pension_fund_manager = window.prompt('Pension fund manager:', n.pension_fund_manager);
                  if (pension_fund_manager === null) return;
                  const equity_pct = window.prompt('Equity allocation %:', String(n.equity_pct));
                  if (equity_pct === null) return;
                  const corporate_debt_pct = window.prompt('Corporate debt allocation %:', String(n.corporate_debt_pct));
                  if (corporate_debt_pct === null) return;
                  const govt_sec_pct = window.prompt('Government securities allocation %:', String(n.govt_sec_pct));
                  if (govt_sec_pct !== null) npsEditMut.mutate({ id: n.id, payload: { pension_fund_manager, equity_pct: Number(equity_pct), corporate_debt_pct: Number(corporate_debt_pct), govt_sec_pct: Number(govt_sec_pct) } });
                }} title="Edit NPS account" className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800"><Pencil className="w-3.5 h-3.5" /></button>
                <button onClick={() => window.confirm('Archive this NPS account? Its contribution history will be retained.') && npsDeleteMut.mutate(n.id)} title="Delete NPS account" className="p-1 rounded text-rose-600 hover:bg-slate-100 dark:hover:bg-slate-800"><Trash2 className="w-3.5 h-3.5" /></button>
              </div>
            </Card>
          ))}
        </div>
      ))}

      {tab === 'bonds' && (bonds.length === 0 ? (
        <EmptyState icon={<Landmark className="w-6 h-6" />} title="No bonds tracked" description="Returned bond principal reduces active principal and is never counted as income." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {bonds.map((b) => (
            <Card key={b.id} className="p-5 space-y-2">
              <div className="flex justify-between">
                <div>
                  <h3 className="font-semibold">{b.bond_name}</h3>
                  <p className="text-xs text-slate-500">{b.issuer} · {b.interest_rate}%</p>
                </div>
                <Badge tone={b.status === 'active' ? 'success' : 'neutral'}>{b.status}</Badge>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs pt-2">
                <div><span className="text-slate-500 block">Outstanding</span><span className="font-bold tabular-nums">{formatINR(b.outstanding_principal)}</span></div>
                <div><span className="text-slate-500 block">Returned</span><span className="font-semibold tabular-nums">{formatINR(b.principal_returned)}</span></div>
                <div><span className="text-slate-500 block">Matures</span><span>{formatDateIST(b.maturity_date)}</span></div>
              </div>
              <div className="flex justify-end gap-3 border-t border-slate-100 dark:border-slate-800 pt-2">
                <button onClick={() => {
                  const amount = window.prompt(`Principal amount to sell/return (outstanding ${formatINR(b.outstanding_principal)}):`);
                  if (!amount) return;
                  const bankId = window.prompt('Bank account ID to receive funds (optional; leave blank to skip):', '');
                  bondRepayMut.mutate({ id: b.id, payload: { repayment_date: getTodayIST(), amount: Number(amount), bank_account_id: bankId ? Number(bankId) : null } });
                }} className="text-xs text-emerald-700 dark:text-emerald-400 hover:underline">Sell / Return Principal</button>
                <button onClick={() => {
                  const bond_name = window.prompt('Bond name:', b.bond_name);
                  if (bond_name === null) return;
                  const issuer = window.prompt('Issuer:', b.issuer);
                  if (issuer === null) return;
                  const interest_rate = window.prompt('Interest rate %:', String(b.interest_rate));
                  if (interest_rate === null) return;
                  const maturity_date = window.prompt('Maturity date (YYYY-MM-DD):', b.maturity_date);
                  if (maturity_date !== null) bondEditMut.mutate({ id: b.id, payload: { bond_name, issuer, interest_rate: Number(interest_rate), maturity_date } });
                }} title="Edit bond" className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800"><Pencil className="w-3.5 h-3.5" /></button>
                <button onClick={() => window.confirm(`Archive ${b.bond_name}? Its payment history will be retained.`) && bondDeleteMut.mutate(b.id)} title="Delete bond" className="p-1 rounded text-rose-600 hover:bg-slate-100 dark:hover:bg-slate-800"><Trash2 className="w-3.5 h-3.5" /></button>
              </div>
            </Card>
          ))}
        </div>
      ))}

      {tab === 'fd' && (fds.length === 0 ? (
        <EmptyState icon={<Landmark className="w-6 h-6" />} title="No Fixed Deposits" description="Add your FDs to monitor maturity dates and interest." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {fds.map((f) => (
            <Card key={f.id} className="p-5">
              <h3 className="font-semibold">{f.bank_name} ({f.interest_rate}%)</h3>
              <p className="text-xl font-bold tabular-nums mt-1">{formatINR(f.current_value)}</p>
              <p className="text-xs text-slate-500 mt-1">Maturity: {formatINR(f.maturity_amount)} on {formatDateIST(f.maturity_date)}</p>
            </Card>
          ))}
        </div>
      ))}

      {tab === 'rd' && (rds.length === 0 ? (
        <EmptyState icon={<Landmark className="w-6 h-6" />} title="No Recurring Deposits" description="Track your RD installments and maturity dates." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {rds.map((r) => (
            <Card key={r.id} className="p-5">
              <h3 className="font-semibold">{r.bank_name} ({r.interest_rate}%)</h3>
              <p className="text-xl font-bold tabular-nums mt-1">{formatINR(r.current_value)}</p>
            </Card>
          ))}
        </div>
      ))}

      {tab === 'other' && (others.length === 0 ? (
        <EmptyState icon={<Landmark className="w-6 h-6" />} title="No PPF, ETF, or Gold holdings" description="Track PPF, Sovereign Gold Bonds, ETFs, and other assets." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {others.map((o) => (
            <Card key={o.id} className="p-5">
              <div className="flex justify-between"><h3 className="font-semibold">{o.name}</h3><Badge>{o.asset_class.toUpperCase()}</Badge></div>
              <p className="text-xl font-bold tabular-nums mt-1">{formatINR(o.current_value)}</p>
              {o.asset_class === 'ppf' && <p className="text-xs text-slate-500">Deposited {formatINR(o.invested_amount)} · Interest rate {o.interest_rate ?? '—'}% p.a.</p>}
              {(o.asset_class === 'etf' || o.asset_class === 'gold') && <p className="text-xs text-slate-500">{o.asset_class === 'etf' ? `${o.symbol} · ${o.units} units` : `${o.gold_karat}K · ${o.units} g`} · {formatINR(o.unit_price)} per {o.asset_class === 'etf' ? 'unit' : 'g'} · Price date {o.price_date ? formatDateIST(o.price_date) : 'not refreshed'}</p>}
            </Card>
          ))}
        </div>
      ))}
    </div>
  );
}
