from parser import (
    extract_financial_statements,
    validate_balance_sheet,
    validate_cash_flow
)
from analysis import calculate_growth, calculate_profitability, calculate_cash_flow, calculate_liquidity
import contextlib
import io
import json
from evidence import build_evidence, export_evidence

def main():
    file_path = "assets/Anthropic, PBC - 424(b)(4).html"

    income_statement, balance_sheet, cash_flow = (
        extract_financial_statements(file_path)
    )

    # send console output to txt file

    output_buffer = io.StringIO()

    with contextlib.redirect_stdout(output_buffer):
        print("\n-- Consolidated Income Statement --")
        print(income_statement.to_string(index=False))

        print("\n-- Consolidated Balance Sheet --")
        print(balance_sheet.to_string(index=False))

        print("\n-- Consolidated Cash Flow Statement --")
        print(cash_flow.to_string(index=False))

        print("\n-- Balance Sheet Reconciliation --")

        for period, difference in validate_balance_sheet(
                balance_sheet
        ).items():
            print(f"{period}: {difference:,.2f}")

        print("\n-- Cash Flow Reconciliation --")

        for period, difference in validate_cash_flow(
                cash_flow
        ).items():
            print(f"{period}: {difference:,.2f}")

        growth_metrics = calculate_growth(income_statement)

        print("\n-- Growth Metrics --")
        print(growth_metrics)

        profitability_metrics = calculate_profitability(income_statement)

        print("\n-- Profitability Metrics --")
        print(profitability_metrics)

        cash_flow_metrics = calculate_cash_flow(income_statement, cash_flow)
        print("\n-- Cash Flow Metrics --")
        print(cash_flow_metrics)

        liquidity_metrics = calculate_liquidity(balance_sheet)
        print("\n-- Liquidity Metrics --")
        print(liquidity_metrics)

        evidence = build_evidence(
            income_statement,
            balance_sheet,
            cash_flow
        )

        export_evidence(evidence, 'financial_evidence.json')
        print('Financial evidence successfully exported to: ' + file_path)

    captured_text = output_buffer.getvalue()


    with open('output.txt', 'w', encoding='UTF-8') as f:
        f.write(captured_text.strip())

if __name__ == "__main__":
    main()
