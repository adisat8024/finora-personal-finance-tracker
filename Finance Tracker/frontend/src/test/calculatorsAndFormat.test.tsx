import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { calcCAGR, calcEMI, calcFD, calcPPF, calcStepUpSIP } from '../lib/calculators';
import { formatINR, getCurrentIndianFY } from '../lib/format';
import { StatCard } from '../components/ui/Primitives';

describe('Indian Formatting & FY Utilities', () => {
  it('formats INR using Indian numbering system', () => {
    expect(formatINR(100000)).toBe('₹1,00,000.00');
    expect(formatINR(1250000, false)).toBe('₹12,50,000');
  });

  it('computes Indian Financial Year (April to March)', () => {
    expect(getCurrentIndianFY(new Date('2026-04-01'))).toBe('2026-27');
    expect(getCurrentIndianFY(new Date('2026-03-31'))).toBe('2025-26');
  });
});

describe('Financial Calculators', () => {
  it('computes EMI accurately', () => {
    const res = calcEMI(500000, 10, 60);
    expect(res.emi).toBeCloseTo(10623.52, 2);
  });

  it('computes Step-up SIP with optional step-up percentage', () => {
    const flat = calcStepUpSIP(10000, 12, 10, 0);
    const stepUp = calcStepUpSIP(10000, 12, 10, 10);
    expect(flat.totalInvested).toBe(1200000);
    expect(stepUp.finalCorpus).toBeGreaterThan(flat.finalCorpus);
  });

  it('computes FD, PPF, and CAGR', () => {
    expect(calcFD(100000, 7, 1).maturityAmount).toBeCloseTo(107185.9, 1);
    expect(calcPPF(150000, 15, 7.1).totalInvested).toBe(2250000);
    expect(calcCAGR(100000, 200000, 5)).toBe(14.87);
  });
});

describe('UI Components', () => {
  it('renders StatCard with formatted INR value', () => {
    render(<StatCard title="Total Assets" value={formatINR(500000)} icon={<span>₹</span>} />);
    expect(screen.getByText('Total Assets')).toBeInTheDocument();
    expect(screen.getByText('₹5,00,000.00')).toBeInTheDocument();
  });
});
