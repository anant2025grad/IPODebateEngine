import pandas as pd
from parser import get_metric


#YoY revenue growth
def percentage_growth(current, previous):
    if pd.isna(current) or pd.isna(previous) or previous == 0:
        return None
    return ((current - previous) / previous) * 100

# reusable function to find ratios quicker
def percentage_ratio(num, denom):
    if pd.isna(num) or pd.isna(denom) or denom == 0:
        return None
    return round(float((num / denom) * 100), 2)

def calculate_ratio(num, denom):
    if pd.isna(num) or pd.isna(denom) or denom == 0:
        return None
    return round(float((num / denom)), 2)

#Compound annual growth rate (CAGR)
def calculate_cagr(beginning, ending, years):
    if pd.isna(beginning) or pd.isna(ending) or beginning <= 0 or ending < 0 or years <= 0:
        return None
    return (((ending / beginning) ** (1 / years)) - 1) * 100

#Calculate growth rate from tables using above two functions
def calculate_growth(income_statement):
    revenue_2023 = get_metric(income_statement, "Revenue", "FY2023")
    revenue_2024 = get_metric(income_statement, "Revenue", "FY2024")
    revenue_2025 = get_metric(income_statement, "Revenue", "FY2025")
    revenue_9m_2025 = get_metric(income_statement, "Revenue", "9M2025")
    revenue_9m_2026 = get_metric(income_statement, "Revenue", "9M2026")

    FY2024_YoY = percentage_growth(revenue_2024, revenue_2023)
    FY2025_YoY = percentage_growth(revenue_2025, revenue_2024)
    YoY_9M_2026 = percentage_growth(revenue_9m_2026, revenue_9m_2025)
    FY23to25CAGR = calculate_cagr(revenue_2023, revenue_2025, 2)

    revenue_growth = {
        "FY2024_YoY": FY2024_YoY,
        "FY2025_YoY": FY2025_YoY,
        "9M2026_YoY": YoY_9M_2026,
        "FY2023_2025_CAGR": FY23to25CAGR
    }

    return {
        key: round(float(value), 2) if value is not None else None
        for key, value in revenue_growth.items()
    }

def calculate_profitability(income_statement):
    periods = [
        "FY2023",
        "FY2024",
        "FY2025",
        "9M2025",
        "9M2026"
    ]

    profitability = {}

    for period in periods:
        revenue = get_metric(income_statement, "Revenue", period)
        operating_income = get_metric(income_statement, "Operating loss", period)
        compute_expense = get_metric(income_statement, "Compute and infrastructure", period)
        personnel_expense = get_metric(income_statement, "Personnel", period)
        operating_expense = get_metric(income_statement, "Total operating expenses", period)

        operating_margin = percentage_ratio(operating_income, revenue)
        compute_ratio = percentage_ratio(compute_expense, revenue)
        personnel_ratio = percentage_ratio(personnel_expense, revenue)
        operating_expense_ratio = percentage_ratio(operating_expense, revenue)

        profitability[period] = {
            "operating_margin": operating_margin,
            "compute_expense_ratio": compute_ratio,
            "personnel_expense_ratio": personnel_ratio,
            "operating_expense_ratio": operating_expense_ratio
        }

    return profitability

def calculate_cash_flow(income_statement,cash_flow):
    periods = income_statement.columns[1:]

    cash_flow_metrics = {}

    for period in periods:
        operating_cash_flow = get_metric(cash_flow, "Net cash provided by (used in) operating activities", period)
        capital_expenditure = get_metric(cash_flow, 	"Purchases of property and equipment", period)
        leased_asset_prepayments = get_metric(cash_flow, 	"Prepayments for leased assets and equipment", period)
        revenue = get_metric(income_statement, "Revenue", period)

        free_cash_flow = (None if pd.isna(operating_cash_flow) or pd.isna(capital_expenditure) else float(operating_cash_flow + capital_expenditure))
        free_cash_flow_margin = percentage_ratio(free_cash_flow, revenue)
        operating_cash_flow_margin = percentage_ratio(operating_cash_flow, revenue)
        capital_expenditure_ratio = percentage_ratio(abs(capital_expenditure), revenue)
        if pd.isna(leased_asset_prepayments) or pd.isna(free_cash_flow):
            free_cash_flow_after_leased_asset_prepayments = None
        else:
            free_cash_flow_after_leased_asset_prepayments = float(free_cash_flow + leased_asset_prepayments)


        cash_flow_metrics[period] = {
            "free_cash_flow": free_cash_flow,
            "fcf_margin": free_cash_flow_margin,
            "operating_cash_flow_margin": operating_cash_flow_margin,
            "capex_ratio": capital_expenditure_ratio,
            "fcf_after_lease_prepayments": free_cash_flow_after_leased_asset_prepayments
        }

    return cash_flow_metrics

def safe_add(a, b):
    if pd.isna(a) or pd.isna(b):
        return None

    return float(a + b)

def safe_subtract(a, b):
    if pd.isna(a) or pd.isna(b):
        return None
    return float(a - b)

def calculate_liquidity(balance_sheet):
    periods = balance_sheet.columns[1:]
    liquidity = {}
    for period in periods:
        current_assets = get_metric(balance_sheet, "Total current assets", period)
        current_liabilities = get_metric(balance_sheet, "Total current liabilities", period)
        cash = get_metric(balance_sheet, "Cash and cash equivalents", period)
        short_term_investments = get_metric(balance_sheet, "Short-term investments", period)
        convertible_debt = get_metric(balance_sheet, "Convertible notes payable", period)
        total_assets = get_metric(balance_sheet, "Total assets", period)
        total_liabilities = get_metric(balance_sheet, "Total liabilities", period)

        current_ratio = calculate_ratio(current_assets, current_liabilities)
        working_capital = safe_subtract(current_assets, current_liabilities)
        liquid_assets = safe_add(cash, short_term_investments)
        convertible_debt_coverage = calculate_ratio(liquid_assets, convertible_debt)
        liabilities_to_assets_ratio = percentage_ratio(total_liabilities, total_assets)

        liquidity[period] = {
            "current_ratio": current_ratio,
            "working_capital": working_capital,
            "liquid_assets": liquid_assets,
            "convertible_debt": None if pd.isna(convertible_debt) else float(convertible_debt),
            "convertible_debt_coverage": convertible_debt_coverage,
            "liabilities_to_assets_ratio": liabilities_to_assets_ratio
        }

    return liquidity
