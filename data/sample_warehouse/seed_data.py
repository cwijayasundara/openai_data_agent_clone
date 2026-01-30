"""Generate sample financial data for the data warehouse."""

import random
from datetime import datetime, timedelta
from pathlib import Path
import duckdb

# Seed for reproducibility
random.seed(42)

# Database path
DB_PATH = Path(__file__).parent / "financial.duckdb"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def create_database():
    """Create the database and tables."""
    conn = duckdb.connect(str(DB_PATH))

    # Read and execute schema
    with open(SCHEMA_PATH) as f:
        schema_sql = f.read()

    # Split by semicolon and execute each statement
    for statement in schema_sql.split(";"):
        statement = statement.strip()
        if statement:
            try:
                conn.execute(statement)
            except Exception as e:
                print(f"Warning: {e}")

    return conn


def seed_accounts(conn):
    """Seed chart of accounts."""
    accounts = [
        # Assets (1xxx)
        (1, "1000", "Cash and Cash Equivalents", "asset", None, "Cash accounts"),
        (2, "1010", "Checking Account", "asset", 1, "Main operating account"),
        (3, "1020", "Savings Account", "asset", 1, "Reserve account"),
        (4, "1100", "Accounts Receivable", "asset", None, "Customer receivables"),
        (5, "1200", "Inventory", "asset", None, "Product inventory"),
        (6, "1300", "Prepaid Expenses", "asset", None, "Prepaid items"),
        (7, "1500", "Fixed Assets", "asset", None, "Long-term assets"),
        (8, "1510", "Equipment", "asset", 7, "Office and production equipment"),
        (9, "1520", "Furniture", "asset", 7, "Office furniture"),

        # Liabilities (2xxx)
        (10, "2000", "Accounts Payable", "liability", None, "Vendor payables"),
        (11, "2100", "Accrued Expenses", "liability", None, "Accrued liabilities"),
        (12, "2200", "Deferred Revenue", "liability", None, "Unearned revenue"),
        (13, "2300", "Short-term Loans", "liability", None, "Current debt"),
        (14, "2500", "Long-term Debt", "liability", None, "Long-term obligations"),

        # Equity (3xxx)
        (15, "3000", "Common Stock", "equity", None, "Shareholder equity"),
        (16, "3100", "Retained Earnings", "equity", None, "Accumulated profits"),
        (17, "3200", "Current Year Earnings", "equity", None, "YTD net income"),

        # Revenue (4xxx)
        (18, "4000", "Revenue", "revenue", None, "All revenue"),
        (19, "4100", "Product Sales", "revenue", 18, "Product revenue"),
        (20, "4200", "Service Revenue", "revenue", 18, "Service income"),
        (21, "4300", "Consulting Revenue", "revenue", 18, "Consulting fees"),
        (22, "4900", "Other Income", "revenue", None, "Misc income"),

        # Expenses (5xxx-9xxx)
        (23, "5000", "Cost of Goods Sold", "expense", None, "Direct costs"),
        (24, "5100", "Direct Materials", "expense", 23, "Raw materials"),
        (25, "5200", "Direct Labor", "expense", 23, "Production labor"),
        (26, "6000", "Operating Expenses", "expense", None, "OpEx"),
        (27, "6100", "Salaries & Wages", "expense", 26, "Employee compensation"),
        (28, "6110", "Employee Benefits", "expense", 26, "Benefits costs"),
        (29, "6200", "Rent & Occupancy", "expense", 26, "Facility costs"),
        (30, "6300", "Utilities", "expense", 26, "Utility bills"),
        (31, "6400", "Office Supplies", "expense", 26, "Supplies"),
        (32, "6500", "Marketing & Advertising", "expense", 26, "Marketing spend"),
        (33, "6600", "Professional Services", "expense", 26, "Legal, accounting, etc"),
        (34, "6700", "Travel & Entertainment", "expense", 26, "T&E"),
        (35, "6800", "Software & Technology", "expense", 26, "Software subscriptions"),
        (36, "7000", "Depreciation & Amortization", "expense", None, "D&A"),
        (37, "8000", "Interest Expense", "expense", None, "Interest costs"),
        (38, "9000", "Income Tax Expense", "expense", None, "Tax provision"),
    ]

    for acc in accounts:
        conn.execute("""
            INSERT INTO accounts (id, account_number, name, account_type, parent_id, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, acc)


def seed_cost_centers(conn):
    """Seed cost centers."""
    cost_centers = [
        (1, "CORP", "Corporate", "John Smith", "CFO"),
        (2, "SALES", "Sales Department", "Jane Doe", "VP Sales"),
        (3, "MKTG", "Marketing", "Bob Wilson", "VP Marketing"),
        (4, "ENG", "Engineering", "Alice Johnson", "VP Engineering"),
        (5, "OPS", "Operations", "Charlie Brown", "VP Operations"),
        (6, "HR", "Human Resources", "Diana Prince", "HR Director"),
        (7, "FIN", "Finance", "Edward Chen", "Controller"),
        (8, "IT", "Information Technology", "Frank Miller", "CIO"),
    ]

    for cc in cost_centers:
        conn.execute("""
            INSERT INTO cost_centers (id, code, name, manager, budget_owner)
            VALUES (?, ?, ?, ?, ?)
        """, cc)


def seed_customers(conn):
    """Seed customers."""
    customers = [
        (1, "CUST001", "Acme Corporation", "accounts@acme.com", "555-0101", "123 Main St", "New York", "NY", "USA", 100000, 30),
        (2, "CUST002", "TechStart Inc", "billing@techstart.com", "555-0102", "456 Tech Blvd", "San Francisco", "CA", "USA", 50000, 30),
        (3, "CUST003", "Global Industries", "ar@global.com", "555-0103", "789 Industrial Way", "Chicago", "IL", "USA", 200000, 45),
        (4, "CUST004", "Local Business LLC", "owner@localbiz.com", "555-0104", "321 Shop St", "Austin", "TX", "USA", 25000, 15),
        (5, "CUST005", "Enterprise Solutions", "finance@enterprise.com", "555-0105", "555 Corporate Dr", "Seattle", "WA", "USA", 150000, 30),
        (6, "CUST006", "Startup Ventures", "cfo@startup.io", "555-0106", "111 Innovation Ave", "Boston", "MA", "USA", 75000, 30),
        (7, "CUST007", "Regional Services", "billing@regional.com", "555-0107", "222 Service Rd", "Denver", "CO", "USA", 60000, 30),
        (8, "CUST008", "National Corp", "ap@national.com", "555-0108", "333 National Blvd", "Miami", "FL", "USA", 180000, 45),
        (9, "CUST009", "Small Biz Co", "info@smallbiz.com", "555-0109", "444 Small St", "Portland", "OR", "USA", 20000, 15),
        (10, "CUST010", "Metro Group", "finance@metro.com", "555-0110", "666 Metro Plaza", "Los Angeles", "CA", "USA", 120000, 30),
    ]

    for cust in customers:
        conn.execute("""
            INSERT INTO customers (id, customer_code, name, email, phone, address, city, state, country, credit_limit, payment_terms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, cust)


def seed_transactions(conn, start_date: datetime, end_date: datetime):
    """Seed financial transactions for the date range."""
    transaction_id = 1

    # Revenue account IDs
    revenue_accounts = [19, 20, 21, 22]

    # Expense account IDs
    expense_accounts = [24, 25, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37]

    # Cost center IDs
    cost_centers = list(range(1, 9))

    current_date = start_date
    while current_date <= end_date:
        # Skip weekends
        if current_date.weekday() >= 5:
            current_date += timedelta(days=1)
            continue

        month = current_date.month

        # Generate daily revenue (more in Q4)
        revenue_multiplier = 1.2 if month >= 10 else (0.9 if month <= 3 else 1.0)
        daily_revenue = random.uniform(8000, 25000) * revenue_multiplier

        # Distribute across revenue accounts
        for rev_acc in revenue_accounts:
            amount = daily_revenue * random.uniform(0.1, 0.4)
            if amount > 100:
                # Debit Cash, Credit Revenue
                conn.execute("""
                    INSERT INTO transactions (id, transaction_date, account_id, cost_center_id, description, debit_amount, reference_type)
                    VALUES (?, ?, 2, ?, 'Daily revenue', ?, 'journal')
                """, (transaction_id, current_date.date(), random.choice([2, 3]), round(amount, 2)))
                transaction_id += 1

                conn.execute("""
                    INSERT INTO transactions (id, transaction_date, account_id, cost_center_id, description, credit_amount, reference_type)
                    VALUES (?, ?, ?, ?, 'Daily revenue', ?, 'journal')
                """, (transaction_id, current_date.date(), rev_acc, random.choice(cost_centers), round(amount, 2)))
                transaction_id += 1

        # Generate daily expenses
        daily_expense = daily_revenue * random.uniform(0.6, 0.85)

        for exp_acc in random.sample(expense_accounts, k=random.randint(3, 7)):
            amount = daily_expense * random.uniform(0.05, 0.25)
            if amount > 50:
                cc_id = random.choice(cost_centers)

                # Debit Expense, Credit Cash/AP
                conn.execute("""
                    INSERT INTO transactions (id, transaction_date, account_id, cost_center_id, description, debit_amount, reference_type)
                    VALUES (?, ?, ?, ?, 'Operating expense', ?, 'journal')
                """, (transaction_id, current_date.date(), exp_acc, cc_id, round(amount, 2)))
                transaction_id += 1

                credit_account = random.choice([2, 10])  # Cash or AP
                conn.execute("""
                    INSERT INTO transactions (id, transaction_date, account_id, cost_center_id, description, credit_amount, reference_type)
                    VALUES (?, ?, ?, ?, 'Operating expense', ?, 'journal')
                """, (transaction_id, current_date.date(), credit_account, cc_id, round(amount, 2)))
                transaction_id += 1

        current_date += timedelta(days=1)

    print(f"Created {transaction_id - 1} transactions")


def seed_invoices_and_payments(conn, start_date: datetime, end_date: datetime):
    """Seed invoices and payments."""
    invoice_id = 1
    payment_id = 1
    invoice_line_id = 1
    payment_app_id = 1

    current_date = start_date
    while current_date <= end_date:
        # Generate 2-5 invoices per week
        if current_date.weekday() in [1, 3]:  # Tuesday and Thursday
            num_invoices = random.randint(2, 5)

            for _ in range(num_invoices):
                customer_id = random.randint(1, 10)
                invoice_date = current_date.date()
                due_date = (current_date + timedelta(days=30)).date()

                # Invoice amount
                subtotal = round(random.uniform(1000, 50000), 2)
                tax_amount = round(subtotal * 0.08, 2)
                total_amount = subtotal + tax_amount

                # Determine status based on age
                days_old = (end_date - current_date).days
                if days_old > 45:
                    status = random.choice(["paid", "paid", "paid", "partial"])
                    amount_paid = total_amount if status == "paid" else round(total_amount * random.uniform(0.3, 0.7), 2)
                elif days_old > 30:
                    status = random.choice(["paid", "partial", "overdue"])
                    amount_paid = total_amount if status == "paid" else (round(total_amount * 0.5, 2) if status == "partial" else 0)
                else:
                    status = random.choice(["sent", "sent", "partial"])
                    amount_paid = 0 if status == "sent" else round(total_amount * 0.3, 2)

                invoice_number = f"INV-{invoice_id:05d}"

                conn.execute("""
                    INSERT INTO invoices (id, invoice_number, customer_id, invoice_date, due_date, subtotal, tax_amount, total_amount, amount_paid, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (invoice_id, invoice_number, customer_id, invoice_date, due_date, subtotal, tax_amount, total_amount, amount_paid, status))

                # Add invoice lines
                num_lines = random.randint(1, 4)
                for _ in range(num_lines):
                    line_desc = random.choice([
                        "Professional Services", "Software License", "Consulting", "Support Services",
                        "Training", "Implementation", "Custom Development", "Maintenance"
                    ])
                    quantity = random.randint(1, 10)
                    unit_price = round(random.uniform(100, 5000), 2)
                    line_total = round(quantity * unit_price, 2)

                    conn.execute("""
                        INSERT INTO invoice_lines (id, invoice_id, description, quantity, unit_price, line_total, account_id, cost_center_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (invoice_line_id, invoice_id, line_desc, quantity, unit_price, line_total,
                          random.choice([19, 20, 21]), random.randint(1, 8)))
                    invoice_line_id += 1

                # Create payment if applicable
                if amount_paid > 0:
                    payment_date = (current_date + timedelta(days=random.randint(5, 35))).date()
                    if payment_date <= end_date.date():
                        payment_number = f"PAY-{payment_id:05d}"
                        payment_method = random.choice(["check", "wire", "ach", "credit_card"])

                        conn.execute("""
                            INSERT INTO payments (id, payment_number, payment_date, customer_id, payment_method, amount, reference, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, 'completed')
                        """, (payment_id, payment_number, payment_date, customer_id, payment_method, amount_paid, invoice_number))

                        # Link payment to invoice
                        conn.execute("""
                            INSERT INTO payment_applications (id, payment_id, invoice_id, amount_applied, applied_date)
                            VALUES (?, ?, ?, ?, ?)
                        """, (payment_app_id, payment_id, invoice_id, amount_paid, payment_date))

                        payment_id += 1
                        payment_app_id += 1

                invoice_id += 1

        current_date += timedelta(days=1)

    print(f"Created {invoice_id - 1} invoices and {payment_id - 1} payments")


def seed_budgets(conn, fiscal_year: int):
    """Seed budget data for a fiscal year."""
    budget_id = 1

    # Budget amounts by account type and cost center
    base_budgets = {
        # Revenue accounts - monthly targets
        19: 150000,  # Product Sales
        20: 80000,   # Service Revenue
        21: 50000,   # Consulting Revenue

        # Expense accounts - monthly budgets
        24: 30000,   # Direct Materials
        25: 45000,   # Direct Labor
        27: 120000,  # Salaries & Wages
        28: 25000,   # Employee Benefits
        29: 15000,   # Rent & Occupancy
        30: 3000,    # Utilities
        31: 2000,    # Office Supplies
        32: 20000,   # Marketing & Advertising
        33: 10000,   # Professional Services
        34: 8000,    # Travel & Entertainment
        35: 12000,   # Software & Technology
    }

    for month in range(1, 13):
        # Seasonal adjustments
        seasonal_factor = 1.0
        if month in [11, 12]:  # Q4 boost
            seasonal_factor = 1.25
        elif month in [1, 2]:  # Q1 slowdown
            seasonal_factor = 0.85

        for account_id, base_amount in base_budgets.items():
            # Distribute across cost centers based on account type
            for cost_center_id in range(1, 9):
                # Weight by cost center
                cc_weight = {
                    1: 0.15,  # Corporate
                    2: 0.20,  # Sales
                    3: 0.15,  # Marketing
                    4: 0.20,  # Engineering
                    5: 0.15,  # Operations
                    6: 0.05,  # HR
                    7: 0.05,  # Finance
                    8: 0.05,  # IT
                }.get(cost_center_id, 0.1)

                budget_amount = round(base_amount * seasonal_factor * cc_weight, 2)

                if budget_amount > 100:  # Only create meaningful budget lines
                    conn.execute("""
                        INSERT INTO budgets (id, fiscal_year, fiscal_period, account_id, cost_center_id, budget_amount)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (budget_id, fiscal_year, month, account_id, cost_center_id, budget_amount))
                    budget_id += 1

    print(f"Created {budget_id - 1} budget records")


def main():
    """Create and seed the database."""
    # Remove existing database if present
    if DB_PATH.exists():
        DB_PATH.unlink()
        print(f"Removed existing database at {DB_PATH}")

    print("Creating database...")
    conn = create_database()

    print("Seeding accounts...")
    seed_accounts(conn)

    print("Seeding cost centers...")
    seed_cost_centers(conn)

    print("Seeding customers...")
    seed_customers(conn)

    # Generate 12 months of data
    end_date = datetime(2024, 12, 31)
    start_date = datetime(2024, 1, 1)

    print(f"Seeding transactions from {start_date.date()} to {end_date.date()}...")
    seed_transactions(conn, start_date, end_date)

    print("Seeding invoices and payments...")
    seed_invoices_and_payments(conn, start_date, end_date)

    print("Seeding budgets...")
    seed_budgets(conn, 2024)

    conn.close()
    print(f"\nDatabase created at: {DB_PATH}")
    print("Done!")


if __name__ == "__main__":
    main()
