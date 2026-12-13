import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil, PiggyBank, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

export function MutualFundsPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [showForm, setShowForm] = useState(false);
  const [fundName, setFundName] = useState('');
  const [amc, setAmc] = useState('');
  const [schemeCode, setSchemeCode] = useState('');
  const [schemeSearch, setSchemeSearch] = useState('');
  const [debouncedSchemeSearch, setDebouncedSchemeSearch] = useState('');
  const [category, setCategory] = useState('Equity');
  const [isElss, setIsElss] = useState(false);
  const [planType, setPlanType] = useState<'Direct' | 'Regular'>('Direct');
  const [optionType, setOptionType] = useState<'Growth' | 'IDCW'>('Growth');

  const { data: funds = [] } = useQuery({
    queryKey: ['mutual-funds'],
    queryFn: () => apiFetch<any[]>('/investments/mutual-funds'),
  });
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSchemeSearch(schemeSearch.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [schemeSearch]);
  const { data: schemeOptions = [], isFetching: isSearchingSchemes } = useQuery({
    queryKey: ['mutual-fund-scheme-search', debouncedSchemeSearch],
    queryFn: () => apiFetch<any[]>(`/investments/mutual-funds/schemes?q=${encodeURIComponent(debouncedSchemeSearch)}`),
    enabled: showForm && debouncedSchemeSearch.length > 0,
    staleTime: 12 * 60 * 60 * 1000,
  });

  const createMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/mutual-funds', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Mutual fund added');
      qc.invalidateQueries({ queryKey: ['mutual-funds'] });
      setShowForm(false);
      setSchemeSearch('');
      setSchemeCode('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const refreshNav = useMutation({
    mutationFn: (id: number) => apiFetch(`/investments/mutual-funds/${id}/refresh-nav`, { method: 'POST' }),
    onSuccess: () => {
      showToast('NAV updated from AMFI');
      qc.invalidateQueries({ queryKey: ['mutual-funds'] });
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const redemptionMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/mutual-funds/${id}/transactions`, { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Mutual fund redemption recorded'); qc.invalidateQueries({ queryKey: ['mutual-funds'] }); qc.invalidateQueries({ queryKey: ['bank-accounts'] }); },
    onError: (e: Error) => showToast(e.message, 'error'),
  });
  const editMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/mutual-funds/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Mutual fund updated'); qc.invalidateQueries({ queryKey: ['mutual-funds'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/investments/mutual-funds/${id}`, { method: 'DELETE' }),
    onSuccess: () => { showToast('Mutual fund archived'); qc.invalidateQueries({ queryKey: ['mutual-funds'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const dailyRefreshMut = useMutation({
    mutationFn: () => apiFetch<any>('/investments/market-data/refresh', { method: 'POST' }),
    onSuccess: (r) => { showToast(`Daily close ${r.stock_price_date || 'not available'}: ${r.stocks_updated} stocks, ${r.mutual_funds_updated} mutual funds, ${r.nps_updated} NPS${r.provider_errors?.length ? ` · Unavailable: ${r.provider_errors.join(', ')}` : ''}`); qc.invalidateQueries({ queryKey: ['stocks'] }); qc.invalidateQueries({ queryKey: ['mutual-funds'] }); qc.invalidateQueries({ queryKey: ['nps'] }); },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Mutual Fund Tracking</h1>
          <p className="text-sm text-slate-500">SIP, Lumpsum, ELSS, AMFI NAV sync & XIRR tracking</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" disabled={dailyRefreshMut.isPending} onClick={() => dailyRefreshMut.mutate()}><RefreshCw className="w-4 h-4" /> Refresh Daily NAV</Button>
          <Button onClick={() => setShowForm(!showForm)}><Plus className="w-4 h-4" /> Add Fund</Button>
        </div>
      </div>

      {showForm && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!schemeOptions.some((scheme: any) => scheme.scheme_code === schemeCode)) {
                showToast('Choose a mutual fund scheme from the suggestions', 'error');
                return;
              }
              createMut.mutate({
                fund_name: fundName,
                amc,
                amfi_scheme_code: schemeCode || null,
                current_nav: schemeOptions.find((scheme: any) => scheme.scheme_code === schemeCode)?.price,
                nav_date: schemeOptions.find((scheme: any) => scheme.scheme_code === schemeCode)?.date,
                scheme_category: category,
                plan_type: planType,
                option_type: optionType,
                is_elss: isElss,
                lock_in_days: isElss ? 1095 : 0,
              });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
          >
            <div className="lg:col-span-4">
              <input list="amfi-mutual-fund-schemes" value={schemeSearch} onChange={(e) => {
                const next = e.target.value;
                setSchemeSearch(next);
                const selected = schemeOptions.find((scheme: any) => scheme.scheme_code === next);
                if (selected) {
                  setSchemeCode(selected.scheme_code);
                  setFundName(selected.name);
                  setAmc(selected.amc || '');
                  setPlanType(selected.plan_type);
                  setOptionType(selected.option_type);
                } else setSchemeCode('');
              }} placeholder="Search and select AMFI scheme by name or code" required autoComplete="off" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
              <datalist id="amfi-mutual-fund-schemes">
                {schemeOptions.map((scheme: any) => <option key={scheme.scheme_code} value={scheme.scheme_code} label={`${scheme.name} · ${scheme.plan_type} ${scheme.option_type}`} />)}
              </datalist>
              {isSearchingSchemes && <span className="text-[10px] text-slate-500">Searching AMFI schemes…</span>}
            </div>
            <input value={fundName} onChange={(e) => setFundName(e.target.value)} placeholder="Fund Name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input value={amc} onChange={(e) => setAmc(e.target.value)} placeholder="AMC (e.g. Parag Parikh)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
              <option value="Equity">Equity</option>
              <option value="Liquid">Liquid</option>
              <option value="Debt">Debt</option>
              <option value="Hybrid">Hybrid</option>
              <option value="ELSS">ELSS</option>
            </select>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={isElss} onChange={(e) => setIsElss(e.target.checked)} /> ELSS (3-yr lock-in)
            </label>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setShowForm(false)}>Cancel</Button>
              <Button type="submit">Save Fund</Button>
            </div>
          </form>
        </Card>
      )}

      {funds.length === 0 ? (
        <EmptyState icon={<PiggyBank className="w-6 h-6" />} title="No mutual funds added" description="Add your SIPs and lumpsum mutual funds to track units, NAV, and returns." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {funds.map((f) => (
            <Card key={f.id} className="p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-base">{f.fund_name}</h3>
                  <p className="text-xs text-slate-500">{f.amc} · {f.plan_type} {f.option_type}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone="info">{f.scheme_category}</Badge>
                  {f.amfi_scheme_code && (
                    <button
                      onClick={() => refreshNav.mutate(f.id)}
                      title="Refresh AMFI NAV"
                      className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <RefreshCw className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div>
                  <span className="text-slate-500 block">Invested</span>
                  <span className="font-semibold tabular-nums">{formatINR(f.invested_amount)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Current Value</span>
                  <span className="font-bold tabular-nums">{formatINR(f.current_value)}</span>
                  <span className="block text-[10px] text-slate-500">NAV {f.current_nav ?? '—'} · Date {f.nav_date ? new Date(`${f.nav_date}T00:00:00`).toLocaleDateString('en-IN') : 'not available'}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Units</span>
                  <span className="font-semibold tabular-nums">{Number(f.total_units).toFixed(4)}</span>
                </div>
              </div>
              <div className="flex flex-wrap justify-end gap-3 border-t border-slate-100 dark:border-slate-800 pt-3">
                <button onClick={() => {
                  const navInput = f.current_nav ? String(f.current_nav) : window.prompt('Enter the current NAV per unit (₹):');
                  if (!navInput || Number(navInput) <= 0) return;
                  const units = window.prompt(`Units to redeem (available ${f.total_units}):`);
                  if (!units) return;
                  const bankId = window.prompt('Bank account ID to receive proceeds (optional; leave blank to skip):', '');
                  redemptionMut.mutate({ id: f.id, payload: { tx_type: 'redemption', transaction_date: getTodayIST(), amount: Number(units) * Number(navInput), nav: Number(navInput), units: Number(units), bank_account_id: bankId ? Number(bankId) : null } });
                }} className="text-xs text-emerald-700 dark:text-emerald-400 hover:underline font-medium">Redeem / Sell Units</button>
                <button onClick={() => {
                  const fund_name = window.prompt('Fund name:', f.fund_name);
                  if (fund_name === null) return;
                  const amc = window.prompt('AMC:', f.amc);
                  if (amc === null) return;
                  const scheme_category = window.prompt('Category:', f.scheme_category);
                  if (scheme_category !== null) editMut.mutate({ id: f.id, payload: { fund_name, amc, scheme_category } });
                }} title="Edit mutual fund" className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800"><Pencil className="w-3.5 h-3.5" /></button>
                <button onClick={() => window.confirm(`Archive ${f.fund_name}? Its transaction history will be retained.`) && deleteMut.mutate(f.id)} title="Delete mutual fund" className="p-1 rounded text-rose-600 hover:bg-slate-100 dark:hover:bg-slate-800"><Trash2 className="w-3.5 h-3.5" /></button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
