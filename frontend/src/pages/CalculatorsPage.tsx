import React, { useMemo, useState } from 'react';
import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import {
  calcCAGR,
  calcEMI,
  calcFD,
  calcInflation,
  calcLumpsum,
  calcPPF,
  calcRD,
  calcStepUpSIP,
  calcSWP,
} from '../lib/calculators';
import { formatINR } from '../lib/format';
import { Badge, Card } from '../components/ui/Primitives';

const formatWholeINR = (value: number | string) => formatINR(value, false);
const pieSlices = (firstName: string, firstValue: number, secondName: string, secondValue: number) => [
  { name: firstName, value: Math.max(0, firstValue) },
  { name: secondName, value: Math.max(0, secondValue) },
].filter((slice) => slice.value > 0);

const CALCULATORS = [
  { id: 'sip', name: 'SIP & Step-up SIP' },
  { id: 'emi', name: 'EMI Calculator' },
  { id: 'swp', name: 'SWP Calculator' },
  { id: 'fd', name: 'FD Calculator' },
  { id: 'rd', name: 'RD Calculator' },
  { id: 'nps', name: 'NPS Calculator' },
  { id: 'ppf', name: 'PPF Calculator' },
  { id: 'lumpsum', name: 'Lumpsum Calculator' },
  { id: 'cagr', name: 'CAGR Calculator' },
  { id: 'simple', name: 'Simple Interest' },
  { id: 'compound', name: 'Compound Interest' },
  { id: 'inflation', name: 'Inflation Calculator' },
  { id: 'prepay', name: 'Loan Prepayment' },
  { id: 'retirement', name: 'Retirement Corpus' },
  { id: 'networth', name: 'Net Worth Estimator' },
] as const;

export function CalculatorsPage() {
  const [active, setActive] = useState<string>('sip');
  const [amount, setAmount] = useState('');
  const [rate, setRate] = useState('');
  const [years, setYears] = useState('');
  const [stepUp, setStepUp] = useState<string>('');
  const [extraVal, setExtraVal] = useState('');

  const result = useMemo(() => {
    const principal = Number(amount);
    const annualRate = Number(rate);
    const duration = Number(years);
    const extraAmount = Number(extraVal);
    const needsExtra = active === 'swp' || active === 'cagr' || active === 'networth';
    const needsRate = active !== 'cagr' && active !== 'networth';
    const needsYears = active !== 'networth';
    if (
      !amount.trim() || !Number.isFinite(principal) || principal <= 0 ||
      (needsRate && (!rate.trim() || !Number.isFinite(annualRate) || annualRate < 0)) ||
      (needsYears && (!years.trim() || !Number.isFinite(duration) || duration <= 0)) ||
      (needsExtra && (!extraVal.trim() || !Number.isFinite(extraAmount) || extraAmount <= 0))
    ) return null;

    if (active === 'sip' || active === 'nps' || active === 'retirement') {
      const s = calcStepUpSIP(principal, annualRate, duration, stepUp ? Number(stepUp) : 0);
      return {
        primaryLabel: 'Estimated Final Corpus',
        primaryValue: formatWholeINR(s.finalCorpus),
        invested: formatWholeINR(s.totalInvested),
        returns: formatWholeINR(s.estimatedReturns),
        chartData: pieSlices('Invested', s.totalInvested, 'Estimated Returns', s.estimatedReturns),
      };
    }
    if (active === 'emi' || active === 'prepay') {
      const e = calcEMI(principal, annualRate, duration * 12);
      return {
        primaryLabel: 'Monthly EMI (Estimate)',
        primaryValue: formatWholeINR(e.emi),
        invested: formatWholeINR(principal),
        returns: formatWholeINR(e.totalInterest),
        chartData: pieSlices('Principal', principal, 'Interest', e.totalInterest),
      };
    }
    if (active === 'swp') {
      const swp = calcSWP(extraAmount, principal, annualRate, duration);
      return {
        primaryLabel: 'Remaining Corpus',
        primaryValue: formatWholeINR(swp.finalCorpus),
        invested: formatWholeINR(swp.totalWithdrawn),
        returns: '—',
        chartData: pieSlices('Withdrawn', swp.totalWithdrawn, 'Remaining Corpus', swp.finalCorpus),
      };
    }
    if (active === 'fd' || active === 'compound') {
      const f = calcFD(principal, annualRate, duration);
      return {
        primaryLabel: 'Maturity Amount',
        primaryValue: formatWholeINR(f.maturityAmount),
        invested: formatWholeINR(f.invested),
        returns: formatWholeINR(f.estimatedReturns),
        chartData: pieSlices('Principal', f.invested, 'Interest', f.estimatedReturns),
      };
    }
    if (active === 'rd') {
      const r = calcRD(principal, annualRate, duration * 12);
      return {
        primaryLabel: 'RD Maturity',
        primaryValue: formatWholeINR(r.maturityAmount),
        invested: formatWholeINR(r.totalInvested),
        returns: formatWholeINR(r.estimatedReturns),
        chartData: pieSlices('Invested', r.totalInvested, 'Estimated Returns', r.estimatedReturns),
      };
    }
    if (active === 'ppf') {
      const p = calcPPF(principal, duration, annualRate);
      return {
        primaryLabel: 'PPF Maturity',
        primaryValue: formatWholeINR(p.maturityAmount),
        invested: formatWholeINR(p.totalInvested),
        returns: formatWholeINR(p.estimatedReturns),
        chartData: pieSlices('Invested', p.totalInvested, 'Estimated Returns', p.estimatedReturns),
      };
    }
    if (active === 'cagr') {
      const c = calcCAGR(principal, extraAmount, duration);
      return {
        primaryLabel: 'CAGR %',
        primaryValue: `${Math.round(c)}% p.a.`,
        invested: formatWholeINR(principal),
        returns: formatWholeINR(extraAmount - principal),
        chartData: pieSlices('Initial Value', principal, 'Growth', extraAmount - principal),
      };
    }
    if (active === 'simple') {
      const si = +(principal * (annualRate / 100) * duration).toFixed(2);
      return {
        primaryLabel: 'Total Amount',
        primaryValue: formatWholeINR(principal + si),
        invested: formatWholeINR(principal),
        returns: formatWholeINR(si),
        chartData: pieSlices('Principal', principal, 'Simple Interest', si),
      };
    }
    if (active === 'inflation') {
      const inf = calcInflation(principal, annualRate, duration);
      return {
        primaryLabel: 'Future Cost',
        primaryValue: formatWholeINR(inf.futureCost),
        invested: formatWholeINR(principal),
        returns: `Purchasing Power: ${formatWholeINR(inf.purchasingPower)}`,
        chartData: pieSlices('Present Cost', principal, 'Inflation Increase', inf.futureCost - principal),
      };
    }
    if (active === 'networth') {
      return {
        primaryLabel: 'Estimated Net Worth',
        primaryValue: formatWholeINR(extraAmount - principal),
        invested: `Assets: ${formatWholeINR(extraAmount)}`,
        returns: `Liabilities: ${formatWholeINR(principal)}`,
        chartData: pieSlices('Assets', extraAmount, 'Liabilities', principal),
      };
    }
    const l = calcLumpsum(principal, annualRate, duration);
    return {
      primaryLabel: 'Estimated Final Value',
      primaryValue: formatWholeINR(l.finalCorpus),
      invested: formatWholeINR(l.totalInvested),
      returns: formatWholeINR(l.estimatedReturns),
      chartData: pieSlices('Invested', l.totalInvested, 'Estimated Returns', l.estimatedReturns),
    };
  }, [active, amount, rate, years, stepUp, extraVal]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">Financial Calculators</h1>
          <p className="text-sm text-slate-500">All 16 planning calculators with documented formulas</p>
        </div>
        <Badge tone="warning">Illustrative Estimates Only</Badge>
      </div>

      <div className="max-w-md">
        <label htmlFor="calculator-select" className="block text-xs font-medium mb-1">Choose calculator</label>
        <select id="calculator-select" value={active} onChange={(event) => setActive(event.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
          {CALCULATORS.map((calculator) => <option key={calculator.id} value={calculator.id}>{calculator.name}</option>)}
        </select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 space-y-4">
          <div>
            <label className="block text-xs font-medium mb-1">
              {active === 'sip' || active === 'rd' || active === 'swp' ? 'Monthly Amount (₹)' : 'Principal / Initial Amount (₹)'}
            </label>
            <input type="number" min="0.01" step="any" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Enter amount" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          {active !== 'cagr' && active !== 'networth' && <div>
            <label className="block text-xs font-medium mb-1">Expected Annual Rate (%)</label>
            <input type="number" step="0.1" min="0" value={rate} onChange={(e) => setRate(e.target.value)} placeholder="Enter annual rate" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>}
          {active !== 'networth' && <div>
            <label className="block text-xs font-medium mb-1">Duration (Years)</label>
            <input type="number" min="1" max="50" step="1" value={years} onChange={(e) => setYears(e.target.value)} placeholder="Enter duration in years" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>}
          {(active === 'sip' || active === 'nps' || active === 'retirement') && (
            <div>
              <label className="block text-xs font-medium mb-1">Annual Step-Up % (Optional)</label>
              <input type="number" step="0.5" min="0" value={stepUp} onChange={(e) => setStepUp(e.target.value)} placeholder="0 (leave blank for flat SIP)" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
          )}
          {(active === 'cagr' || active === 'swp' || active === 'networth') && (
            <div>
              <label className="block text-xs font-medium mb-1">
                {active === 'cagr' ? 'Final Value (₹)' : active === 'swp' ? 'Initial Corpus (₹)' : 'Total Assets (₹)'}
              </label>
              <input type="number" min="0.01" step="any" value={extraVal} onChange={(e) => setExtraVal(e.target.value)} placeholder="Enter amount" className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            </div>
          )}
        </Card>

        <Card className="p-5 lg:col-span-2 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <p className="text-xs text-slate-500">{result?.primaryLabel ?? 'Calculator result'}</p>
              <p className="text-xl font-bold tabular-nums text-navy-700 dark:text-blue-400 mt-1">{result?.primaryValue ?? 'Enter the required values'}</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <p className="text-xs text-slate-500">Total Invested / Principal</p>
              <p className="text-lg font-semibold tabular-nums mt-1">{result?.invested ?? '—'}</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <p className="text-xs text-slate-500">Estimated Returns / Interest</p>
              <p className="text-lg font-semibold tabular-nums text-emerald-600 mt-1">{result?.returns ?? '—'}</p>
            </div>
          </div>

          {result !== null && result.chartData.length > 0 && (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={result.chartData} dataKey="value" nameKey="name" cx="50%" cy="45%" innerRadius={48} outerRadius={92} paddingAngle={3} label={({ name, percent }) => `${name} ${Math.round((percent || 0) * 100)}%`}>
                    <Cell fill="#3b82f6" />
                    <Cell fill="#10b981" />
                  </Pie>
                  <Tooltip formatter={(value: number) => formatWholeINR(value)} />
                  <Legend verticalAlign="bottom" height={32} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
