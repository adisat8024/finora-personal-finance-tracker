# Financial Formulas & Accounting Rules

All monetary calculations use `Decimal` (PostgreSQL `NUMERIC(18, 2)` / `NUMERIC(18, 4)`) to prevent floating-point drift.

## 1. Central Accounting Rules (No Double-Counting)
- **Stock Purchase**: Bank `current_balance` decreases by `qty * price + brokerage`; `StockPurchaseLot` is created; regular consumption expenses do not increase.
- **Stock Sale (FIFO)**: Oldest `StockPurchaseLot`s (`remaining_quantity > 0`) are consumed first ordered by `(purchase_date ASC, id ASC)`. `cost_basis` includes pro-rata brokerage. `is_ltcg = holding_days_avg > 365`.
- **Credit Card Expense**: Increases `CreditCard.outstanding_amount` (and reduces shared pool available limit if `shared_limit_id` is set). Bank balance does **not** decrease yet.
- **Credit Card Bill Payment**: Decreases Bank `current_balance` and decreases `CreditCard.outstanding_amount`. Never creates a duplicate expense.
- **Bond Interest**: Increases Bank `current_balance` (net of TDS) and records `Income` (`income_type="bond_interest"`). Bond `outstanding_principal` is unchanged.
- **Bond Principal Repayment**: Increases Bank `current_balance`, increases `Bond.principal_returned`, decreases `Bond.outstanding_principal`. **Never** counted as `Income` and **excluded** from emergency liquidity.

## 2. Calculator Formulas
- **EMI**: $EMI = \frac{P \cdot r \cdot (1+r)^n}{(1+r)^n - 1}$, where $r = \frac{\text{annual\_rate}}{12 \times 100}$.
- **SIP / Step-up SIP**: Monthly compounding $FV_m = (FV_{m-1} + C_y) \cdot (1 + r)$, where $C_y$ increases annually by optional `step_up_pct`.
- **Fixed Deposit**: $A = P \cdot (1 + \frac{r}{n})^{n \cdot t}$ with quarterly compounding ($n = 4$) by default.
- **CAGR**: $\left(\left(\frac{\text{Final}}{\text{Initial}}\right)^{1/n} - 1\right) \times 100$.
- **Indian Income Tax (Estimate)**: Supports New Regime (₹75,000 standard deduction, rebate up to ₹12L) and Old Regime (₹50,000 standard deduction, 80C up to ₹1.5L, 80CCD(1B) up to ₹50k), plus STCG (20%), LTCG (12.5% above ₹1.25L), and 4% Health & Education Cess.
