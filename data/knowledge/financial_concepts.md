# Financial Concepts Guide

## Double-Entry Accounting

Every financial transaction affects at least two accounts. The fundamental equation is:

**Assets = Liabilities + Equity**

### Debits and Credits

| Account Type | Debit (DR) | Credit (CR) |
|-------------|------------|-------------|
| Assets | Increase | Decrease |
| Liabilities | Decrease | Increase |
| Equity | Decrease | Increase |
| Revenue | Decrease | Increase |
| Expenses | Increase | Decrease |

### Example Transaction

When a customer pays an invoice:
- Debit: Cash (Asset increases)
- Credit: Accounts Receivable (Asset decreases)

## Key Financial Statements

### Income Statement (P&L)

Shows profitability over a period:

```
Revenue
- Cost of Goods Sold
= Gross Profit
- Operating Expenses
= Operating Income
- Interest & Taxes
= Net Income
```

### Balance Sheet

Shows financial position at a point in time:

```
Assets = Liabilities + Equity
```

## Common Financial Metrics

### Profitability Ratios

- **Gross Margin** = Gross Profit / Revenue
- **Operating Margin** = Operating Income / Revenue
- **Net Margin** = Net Income / Revenue

### Liquidity Ratios

- **Current Ratio** = Current Assets / Current Liabilities
- **Quick Ratio** = (Current Assets - Inventory) / Current Liabilities

### Accounts Receivable Metrics

- **DSO (Days Sales Outstanding)** = (AR / Revenue) × Days
- **AR Turnover** = Revenue / Average AR

## Budget Variance Analysis

**Variance** = Actual - Budget

For expenses:
- Positive variance = Over budget (unfavorable)
- Negative variance = Under budget (favorable)

For revenue:
- Positive variance = Above target (favorable)
- Negative variance = Below target (unfavorable)

## Account Numbering Convention

Our chart of accounts follows this structure:

- **1xxx** - Assets (Cash, Receivables, Fixed Assets)
- **2xxx** - Liabilities (Payables, Loans, Accruals)
- **3xxx** - Equity (Capital, Retained Earnings)
- **4xxx** - Revenue (Sales, Services, Other Income)
- **5xxx** - Cost of Goods Sold (Direct Materials, Direct Labor)
- **6xxx** - Operating Expenses (Salaries, Rent, Utilities)
- **7xxx** - Depreciation & Amortization
- **8xxx** - Interest Expense
- **9xxx** - Taxes

## Fiscal Periods

Our fiscal year aligns with the calendar year (January - December).

- Q1: January - March
- Q2: April - June
- Q3: July - September
- Q4: October - December

## Data Quality Notes

- All monetary amounts are in USD
- Dates are stored in ISO format (YYYY-MM-DD)
- NULL values may indicate missing data or not applicable
- Historical transactions are immutable; corrections use adjustment entries
