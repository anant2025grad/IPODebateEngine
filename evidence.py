import json
import pandas as pd
from analysis import(
    calculate_growth,
    calculate_profitability,
    calculate_cash_flow,
    calculate_liquidity
)


def dataframe_to_dict(df):
    if df['Metric'].duplicated().any():
        raise ValueError('duplicate financial metric names detected')
    result = df.astype("object").where(pd.notnull(df), None).set_index("Metric").T.to_dict(orient="index")
    return result

test_df = pd.DataFrame({
    "Metric": ["Revenue", "Operating loss", "Other expenses"],
    "FY2023": [41, -551, float("nan")],
    "FY2024": [386, -2980, 50]
})

print(dataframe_to_dict(test_df))



def build_evidence(income_statement, balance_sheet, cash_flow):
    metadata = {
        "company": "Anthropic, PBC",
        "filing_type": "424B4",
        "source_file": "Anthropic, PBC - 424(b)(4).html",
        "currency": "USD",
        "monetary_unit": "millions",
        "share_unit": "thousands",
        "per_share_unit": "USD",
        "unit_verification": {
            "verified": True,
            "method": "Financial statement heading inspection",
            "balance_sheet": "F-6 to F-7",
            "income_statement": "F-8",
            "cash_flow": "F-13 to F-14"
        }
    }
    financial_statements = {
        'income_statement': dataframe_to_dict(income_statement),
        'balance_sheet': dataframe_to_dict(balance_sheet),
        'cash_flow': dataframe_to_dict(cash_flow)
    }

    financial_analysis = {
        'revenue_growth': calculate_growth(income_statement),
        'profitability': calculate_profitability(income_statement),
        'cash_flow': calculate_cash_flow(income_statement, cash_flow),
        'liquidity': calculate_liquidity(balance_sheet),
    }

    return {
        'metadata': metadata,
        'financial_statements': financial_statements,
        'financial_analysis': financial_analysis
    }


def export_evidence(evidence, file_path):
    with open(file_path, "w", encoding='UTF-8') as f:
        json.dump(evidence, f, ensure_ascii=False, indent=4, allow_nan=False)


