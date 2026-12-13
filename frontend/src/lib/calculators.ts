export interface CalculatorSeriesPoint {
  year: number;
  invested: number;
  corpus: number;
  returns: number;
}

export function calcEMI(principal: number, annualRate: number, months: number) {
  if (months <= 0 || principal <= 0) return { emi: 0, totalInterest: 0, totalPayment: 0 };
  if (annualRate === 0) {
    const emi = +(principal / months).toFixed(2);
    return { emi, totalInterest: 0, totalPayment: +(emi * months).toFixed(2) };
  }
  const r = annualRate / 12 / 100;
  const pow = Math.pow(1 + r, months);
  const emi = (principal * r * pow) / (pow - 1);
  const totalPayment = emi * months;
  return {
    emi: +emi.toFixed(2),
    totalInterest: +(totalPayment - principal).toFixed(2),
    totalPayment: +totalPayment.toFixed(2),
  };
}

export function calcStepUpSIP(monthlyAmount: number, annualRate: number, years: number, stepUpPct = 0) {
  const r = annualRate / 12 / 100;
  let corpus = 0;
  let invested = 0;
  let currentSip = monthlyAmount;
  const series: CalculatorSeriesPoint[] = [];

  for (let yr = 1; yr <= years; yr++) {
    for (let m = 0; m < 12; m++) {
      corpus = (corpus + currentSip) * (1 + r);
      invested += currentSip;
    }
    series.push({
      year: yr,
      invested: +invested.toFixed(2),
      corpus: +corpus.toFixed(2),
      returns: +(corpus - invested).toFixed(2),
    });
    if (stepUpPct > 0) {
      currentSip = currentSip * (1 + stepUpPct / 100);
    }
  }
  return {
    totalInvested: +invested.toFixed(2),
    finalCorpus: +corpus.toFixed(2),
    estimatedReturns: +(corpus - invested).toFixed(2),
    series,
  };
}

export function calcFD(principal: number, annualRate: number, years: number, compoundsPerYear = 4) {
  const maturity = principal * Math.pow(1 + annualRate / 100 / compoundsPerYear, compoundsPerYear * years);
  return {
    invested: +principal.toFixed(2),
    maturityAmount: +maturity.toFixed(2),
    estimatedReturns: +(maturity - principal).toFixed(2),
  };
}

export function calcRD(monthlyDeposit: number, annualRate: number, months: number) {
  const r = annualRate / 100;
  let maturity = 0;
  for (let m = months; m >= 1; m--) {
    maturity += monthlyDeposit * Math.pow(1 + r / 4, 4 * (m / 12));
  }
  const invested = monthlyDeposit * months;
  return {
    totalInvested: +invested.toFixed(2),
    maturityAmount: +maturity.toFixed(2),
    estimatedReturns: +(maturity - invested).toFixed(2),
  };
}

export function calcLumpsum(principal: number, annualRate: number, years: number) {
  const corpus = principal * Math.pow(1 + annualRate / 100, years);
  return {
    totalInvested: +principal.toFixed(2),
    finalCorpus: +corpus.toFixed(2),
    estimatedReturns: +(corpus - principal).toFixed(2),
  };
}

export function calcCAGR(initialValue: number, finalValue: number, years: number) {
  if (initialValue <= 0 || years <= 0) return 0;
  return +((Math.pow(finalValue / initialValue, 1 / years) - 1) * 100).toFixed(2);
}

export function calcPPF(yearlyDeposit: number, years = 15, rate = 7.1) {
  let balance = 0;
  let invested = 0;
  const series: CalculatorSeriesPoint[] = [];
  for (let yr = 1; yr <= years; yr++) {
    balance = (balance + yearlyDeposit) * (1 + rate / 100);
    invested += yearlyDeposit;
    series.push({
      year: yr,
      invested: +invested.toFixed(2),
      corpus: +balance.toFixed(2),
      returns: +(balance - invested).toFixed(2),
    });
  }
  return {
    totalInvested: +invested.toFixed(2),
    maturityAmount: +balance.toFixed(2),
    estimatedReturns: +(balance - invested).toFixed(2),
    series,
  };
}

export function calcSWP(corpus: number, monthlyWithdrawal: number, annualRate: number, years: number) {
  const r = annualRate / 12 / 100;
  let balance = corpus;
  let withdrawn = 0;
  const series: CalculatorSeriesPoint[] = [];
  for (let yr = 1; yr <= years; yr++) {
    for (let m = 0; m < 12; m++) {
      if (balance <= 0) break;
      balance = balance * (1 + r) - monthlyWithdrawal;
      if (balance < 0) {
        withdrawn += monthlyWithdrawal + balance;
        balance = 0;
      } else {
        withdrawn += monthlyWithdrawal;
      }
    }
    series.push({
      year: yr,
      invested: +withdrawn.toFixed(2),
      corpus: +balance.toFixed(2),
      returns: 0,
    });
  }
  return {
    totalWithdrawn: +withdrawn.toFixed(2),
    finalCorpus: +balance.toFixed(2),
    series,
  };
}

export function calcInflation(presentAmount: number, inflationRate: number, years: number) {
  const futureCost = presentAmount * Math.pow(1 + inflationRate / 100, years);
  const purchasingPower = presentAmount / Math.pow(1 + inflationRate / 100, years);
  return {
    futureCost: +futureCost.toFixed(2),
    purchasingPower: +purchasingPower.toFixed(2),
  };
}
