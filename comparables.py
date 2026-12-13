import json
import math
from datetime import datetime, timezone
from statistics import mean, median

import yfinance as yf

COMPARABLE_COMPANIES = {
    'MSFT': 'Microsoft',
    'GOOGL': 'Alphabet',
    'PLTR': 'Palantir',
}


def safe_number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def safe_ratio(numerator, denominator, multiplier=1):
    numerator = safe_number(numerator)
    denominator = safe_number(denominator)
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return round(numerator / denominator * multiplier, 4)


def to_millions(value):
    value = safe_number(value)
    return round(value / 1_000_000, 4) if value is not None else None


def fetch_company(symbol, name):
    info = yf.Ticker(symbol).info
    if not info:
        raise ValueError('No company information returned')
    if info.get('currency') != 'USD' or info.get('financialCurrency') != 'USD':
        raise ValueError('Market and financial currencies must both be USD')

    market_cap = safe_number(info.get('marketCap'))
    enterprise_value = safe_number(info.get('enterpriseValue'))
    revenue = safe_number(info.get('totalRevenue'))
    debt = safe_number(info.get('totalDebt'))
    cash = safe_number(info.get('totalCash'))
    ebitda = safe_number(info.get('ebitda'))
    fcf = safe_number(info.get('freeCashflow'))
    operating_margin = safe_number(info.get('operatingMargins'))
    growth = safe_number(info.get('revenueGrowth'))
    ev_source = 'enterpriseValue'
    if enterprise_value is None:
        if all(v is not None for v in (market_cap, debt, cash)):
            enterprise_value = market_cap + debt - cash
            ev_source = 'simplified_market_cap_plus_debt_minus_cash'
        else:
            ev_source = None

    return {
        'ticker': symbol,
        'company': name,
        'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
        'currency': 'USD',
        'monetary_unit': 'millions',
        'source': 'Yahoo Finance via yfinance',
        'enterprise_value_source': ev_source,
        'financials': {
            'market_cap': to_millions(market_cap),
            'enterprise_value': to_millions(enterprise_value),
            'revenue_ttm': to_millions(revenue),
            'total_debt': to_millions(debt),
            'total_cash': to_millions(cash),
            'ebitda_ttm': to_millions(ebitda),
            'free_cash_flow_provider': to_millions(fcf),
        },
        'metrics': {
            'ev_to_revenue': safe_ratio(enterprise_value, revenue),
            'price_to_sales': safe_ratio(market_cap, revenue),
            'ev_to_ebitda': safe_ratio(enterprise_value, ebitda),
            'operating_margin_pct_provider': round(operating_margin * 100, 4) if operating_margin is not None else None,
            'revenue_growth_pct_quarterly_yoy_provider': round(growth * 100, 4) if growth is not None else None,
            'fcf_margin_pct_provider_based': safe_ratio(fcf, revenue, 100),
        },
    }


def summarize_metrics(companies):
    metric_names = (
        'ev_to_revenue', 'price_to_sales', 'ev_to_ebitda',
        'operating_margin_pct_provider',
        'revenue_growth_pct_quarterly_yoy_provider',
        'fcf_margin_pct_provider_based',
    )
    summary = {}
    for metric in metric_names:
        values = [c['metrics'][metric] for c in companies.values()
                  if c['metrics'][metric] is not None]
        summary[metric] = {
            'sample_size': len(values),
            'min': min(values) if values else None,
            'max': max(values) if values else None,
            'mean': round(mean(values), 4) if values else None,
            'median': round(median(values), 4) if values else None,
        }
    return summary


def build_comparable_evidence():
    companies = {}
    errors = {}
    for symbol, name in COMPARABLE_COMPANIES.items():
        print(f'Retrieving {name} ({symbol})...')
        try:
            companies[symbol] = fetch_company(symbol, name)
        except Exception as exc:
            errors[symbol] = str(exc)
            print(f'WARNING: {symbol}: {exc}')
    if not companies:
        raise RuntimeError('No comparable company data retrieved; export aborted.')
    return {
        'metadata': {
            'source': 'Yahoo Finance via yfinance',
            'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
            'currency': 'USD',
            'monetary_unit': 'millions',
            'requested_company_count': len(COMPARABLE_COMPANIES),
            'company_count': len(companies),
            'complete_company_fetch': not errors,
            'limitations': [
                'Provider fields may be delayed, missing, or use different reporting dates.',
                'Revenue growth is provider-reported quarterly year-over-year growth, not annual growth.',
                'Provider free cash flow and operating margin periods are not independently verified.',
                'FCF margin assumes provider free cash flow is comparable to trailing revenue.',
                'Comparable companies are reference points, not direct equivalents to the IPO case study.',
                'Retrieval timestamp is not the market quote or financial statement date.',
            ],
        },
        'companies': companies,
        'summary': summarize_metrics(companies),
        'errors': errors,
    }


def export_evidence(evidence, file_path='comparable_evidence.json'):
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(evidence, f, indent=4, ensure_ascii=False, allow_nan=False)


def main():
    evidence = build_comparable_evidence()
    print('\nCOMPARABLE COMPANY SUMMARY (USD millions)')
    print('=' * 60)
    for symbol, company in evidence['companies'].items():
        print(f'\n{symbol} - {company["company"]}')
        for group in ('financials', 'metrics'):
            for key, value in company[group].items():
                print(f'  {key}: {value:,.2f}' if value is not None else f'  {key}: N/A')
    print('\nAGGREGATE METRICS')
    for metric, stats in evidence['summary'].items():
        print(f'{metric}: {stats}')
    if evidence['errors']:
        print('\nWARNING: Partial company coverage. Review errors before use.')
    export_evidence(evidence)
    print('\nComparable evidence exported to comparable_evidence.json')


if __name__ == '__main__':
    main()
