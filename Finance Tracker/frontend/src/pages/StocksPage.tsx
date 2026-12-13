import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil, Plus, RefreshCw, Trash2, TrendingUp } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatINR, getTodayIST } from '../lib/format';
import { Badge, Button, Card, EmptyState, useToast } from '../components/ui/Primitives';

export function StocksPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [showBuy, setShowBuy] = useState(false);
  const [company, setCompany] = useState('');
  const [symbol, setSymbol] = useState('');
  const [symbolSearch, setSymbolSearch] = useState('');
  const [debouncedSymbolSearch, setDebouncedSymbolSearch] = useState('');
  const [sector, setSector] = useState('IT');
  const [qty, setQty] = useState('');
  const [price, setPrice] = useState('');
  const [charges, setCharges] = useState('0');
  const [buyDate, setBuyDate] = useState(getTodayIST());
  const [bankId, setBankId] = useState('');

  const { data: stocks = [] } = useQuery({ queryKey: ['stocks'], queryFn: () => apiFetch<any[]>('/investments/stocks') });
  const { data: banks = [] } = useQuery({ queryKey: ['bank-accounts'], queryFn: () => apiFetch<any[]>('/bank-accounts') });
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSymbolSearch(symbolSearch.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [symbolSearch]);
  const { data: symbolOptions = [], isFetching: isSearchingSymbols } = useQuery({
    queryKey: ['stock-symbol-search', debouncedSymbolSearch],
    queryFn: () => apiFetch<any[]>(`/investments/stocks/symbols?q=${encodeURIComponent(debouncedSymbolSearch)}`),
    enabled: showBuy && debouncedSymbolSearch.length > 0,
    staleTime: 12 * 60 * 60 * 1000,
  });

  const buyMut = useMutation({
    mutationFn: (payload: any) => apiFetch('/investments/stocks/buy', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      showToast('Stock purchase lot recorded');
      qc.invalidateQueries({ queryKey: ['stocks'] });
      qc.invalidateQueries({ queryKey: ['bank-accounts'] });
      setShowBuy(false);
      setCompany('');
      setSymbol('');
      setSymbolSearch('');
      setQty('');
      setPrice('');
    },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  const priceMut = useMutation({
    mutationFn: ({ id, current_price }: { id: number; current_price: number }) =>
      apiFetch(`/investments/stocks/${id}/price`, { method: 'PATCH', body: JSON.stringify({ current_price }) }),
    onSuccess: () => {
      showToast('Market price updated');
      qc.invalidateQueries({ queryKey: ['stocks'] });
    },
  });

  const saleMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/stocks/${id}/sell`, { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Stock sale recorded'); qc.invalidateQueries({ queryKey: ['stocks'] }); qc.invalidateQueries({ queryKey: ['bank-accounts'] }); },
    onError: (e: Error) => showToast(e.message, 'error'),
  });
  const editMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: any }) => apiFetch(`/investments/stocks/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
    onSuccess: () => { showToast('Stock updated'); qc.invalidateQueries({ queryKey: ['stocks'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/investments/stocks/${id}`, { method: 'DELETE' }),
    onSuccess: () => { showToast('Stock archived'); qc.invalidateQueries({ queryKey: ['stocks'] }); }, onError: (e: Error) => showToast(e.message, 'error'),
  });
  const refreshMut = useMutation({
    mutationFn: () => apiFetch<any>('/investments/market-data/refresh', { method: 'POST' }),
    onSuccess: (r) => { showToast(`Daily close ${r.stock_price_date || 'not available'}: ${r.stocks_updated} stocks, ${r.mutual_funds_updated} mutual funds, ${r.nps_updated} NPS${r.provider_errors?.length ? ` · Unavailable: ${r.provider_errors.join(', ')}` : ''}`); qc.invalidateQueries({ queryKey: ['stocks'] }); qc.invalidateQueries({ queryKey: ['mutual-funds'] }); qc.invalidateQueries({ queryKey: ['nps'] }); },
    onError: (e: Error) => showToast(e.message, 'error'),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">📈 Stock Portfolio (FIFO)</h1>
          <p className="text-sm text-slate-500">Lot-wise cost basis, FIFO realised P&L, corporate actions & manual price fallback</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" disabled={refreshMut.isPending} onClick={() => refreshMut.mutate()}><RefreshCw className="w-4 h-4" /> Refresh Daily Prices</Button>
          <Button onClick={() => setShowBuy(!showBuy)}><Plus className="w-4 h-4" /> Buy Stock</Button>
        </div>
      </div>

      {showBuy && (
        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!symbolOptions.some((option: any) => option.symbol === symbol.toUpperCase())) {
                showToast('Choose a listed NSE symbol from the suggestions', 'error');
                return;
              }
              buyMut.mutate({
                company_name: company,
                symbol,
                exchange: 'NSE',
                sector,
                purchase_date: buyDate,
                quantity: Number(qty),
                purchase_price: Number(price),
                brokerage_and_charges: Number(charges || 0),
                bank_account_id: bankId ? Number(bankId) : null,
              });
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
          >
            <input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Company Name" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <div>
              <input list="nse-stock-symbols" value={symbolSearch} onChange={(e) => {
                const next = e.target.value;
                setSymbolSearch(next);
                const selected = symbolOptions.find((option: any) => option.symbol === next.toUpperCase());
                if (selected) { setSymbol(selected.symbol); setCompany(selected.company_name); }
                else setSymbol('');
              }} placeholder="Search NSE symbol or company" required autoComplete="off" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
              <datalist id="nse-stock-symbols">
                {symbolOptions.map((option: any) => <option key={option.symbol} value={option.symbol} label={option.company_name} />)}
              </datalist>
              {isSearchingSymbols && <span className="text-[10px] text-slate-500">Searching listed NSE symbols…</span>}
            </div>
            <input value={sector} onChange={(e) => setSector(e.target.value)} placeholder="Sector" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="date" value={buyDate} onChange={(e) => setBuyDate(e.target.value)} required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" step="0.0001" value={qty} onChange={(e) => setQty(e.target.value)} placeholder="Quantity" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Buy Price (₹)" required className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input type="number" step="0.01" value={charges} onChange={(e) => setCharges(e.target.value)} placeholder="Brokerage & Charges" className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <select value={bankId} onChange={(e) => setBankId(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
              <option value="">Bank Account (Optional)</option>
              {banks.map((b) => (
                <option key={b.id} value={b.id}>{b.bank_name} - {b.account_nickname}</option>
              ))}
            </select>
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setShowBuy(false)}>Cancel</Button>
              <Button type="submit">Record Purchase</Button>
            </div>
          </form>
        </Card>
      )}

      {stocks.length === 0 ? (
        <EmptyState icon={<TrendingUp className="w-6 h-6" />} title="No stock holdings yet" description="Add your first stock purchase lot to track FIFO cost basis and returns." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-slate-500">
              <tr>
                <th className="p-3 text-left">Stock</th>
                <th className="p-3 text-left">Sector</th>
                <th className="p-3 text-right">Qty</th>
                <th className="p-3 text-right">Invested</th>
                <th className="p-3 text-right">Daily Close</th>
                <th className="p-3 text-right">Current Value</th>
                <th className="p-3 text-right">Unrealised P&L</th>
                <th className="p-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {stocks.map((s) => (
                <tr key={s.id}>
                  <td className="p-3">
                    <p className="font-semibold">{s.symbol}</p>
                    <p className="text-xs text-slate-500">{s.company_name} · {s.exchange}</p>
                  </td>
                  <td className="p-3"><Badge>{s.sector}</Badge></td>
                  <td className="p-3 text-right tabular-nums">{Number(s.remaining_quantity)}</td>
                  <td className="p-3 text-right tabular-nums">{formatINR(s.invested_value)}</td>
                  <td className="p-3 text-right tabular-nums">{s.current_price ? <>{formatINR(s.current_price)}<span className="block text-[10px] text-slate-500">Close {s.market_price_date ? new Date(`${s.market_price_date}T00:00:00`).toLocaleDateString('en-IN') : 'date unavailable'}</span></> : 'No price yet'}</td>
                  <td className="p-3 text-right tabular-nums font-semibold">{formatINR(s.current_value)}</td>
                  <td className={`p-3 text-right tabular-nums font-semibold ${Number(s.unrealised_pnl) >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                    {formatINR(s.unrealised_pnl)}
                  </td>
                  <td className="p-3 text-right">
                    <div className="flex justify-end gap-2">
                    <button onClick={() => {
                      const quantity = window.prompt(`Shares to sell (available ${s.remaining_quantity}):`);
                      if (!quantity) return;
                      const sellingPrice = window.prompt('Sale price per share (₹):', String(s.current_price || ''));
                      if (!sellingPrice) return;
                      saleMut.mutate({ id: s.id, payload: { selling_date: getTodayIST(), quantity_sold: Number(quantity), selling_price: Number(sellingPrice) } });
                    }} className="text-xs text-emerald-700 dark:text-emerald-400 hover:underline font-medium">Sell</button>
                    <button onClick={() => {
                      const company_name = window.prompt('Company name:', s.company_name);
                      if (company_name === null) return;
                      const sector = window.prompt('Sector:', s.sector);
                      if (sector !== null) editMut.mutate({ id: s.id, payload: { company_name, sector } });
                    }} title="Edit stock" className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800"><Pencil className="w-3.5 h-3.5" /></button>
                    <button onClick={() => window.confirm(`Archive ${s.symbol}? Its transaction history will be retained.`) && deleteMut.mutate(s.id)} title="Delete stock" className="p-1 rounded text-rose-600 hover:bg-slate-100 dark:hover:bg-slate-800"><Trash2 className="w-3.5 h-3.5" /></button>
                    <button
                      onClick={() => {
                        const val = window.prompt(`Enter current market price for ${s.symbol} (₹):`);
                        if (val && !Number.isNaN(Number(val))) {
                          priceMut.mutate({ id: s.id, current_price: Number(val) });
                        }
                      }}
                      className="text-xs text-navy-700 dark:text-blue-400 hover:underline font-medium"
                    >
                      Update Price
                    </button>
                    </div>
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
