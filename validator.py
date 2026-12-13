import json
import math
from collections import Counter
from debate_context import verify_evidence_integrity


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def normalize(value):
    return ' '.join(str(value).strip().lower().split())



def expected_unit(entry, metadata):

    metric = entry.get("metric", "").lower()
    kind = entry["type"]

    financial_metadata = metadata.get("financial", {})

    monetary_unit = financial_metadata.get("monetary_unit")
    currency = financial_metadata.get("currency")
    share_unit = financial_metadata.get("share_unit")

    # Comparable company summary statistics
    if kind == "comparable_summary":
        if entry.get("statistic") == "sample_size":
            return "count"

    # Comparable company metrics
    if kind.startswith("comparable"):

        if "pct" in metric:
            return "percent"

        if metric in (
            "ev_to_revenue",
            "price_to_sales",
            "ev_to_ebitda"
        ):
            return "multiple"

        if (
            kind == "comparable_company"
            and entry.get("category") == "financials"
        ):
            return "usd millions"

    # Calculated financial metrics
    if kind == "financial_calculation":

        percentage_metrics = (
            "operating_margin",
            "compute_expense_ratio",
            "personnel_expense_ratio",
            "operating_expense_ratio",
            "fcf_margin",
            "operating_cash_flow_margin",
            "capex_ratio",
            "liabilities_to_assets_ratio"
        )

        if (
            entry.get("category") == "revenue_growth"
            or metric in percentage_metrics
        ):
            return "percent"

        if metric in (
            "current_ratio",
            "convertible_debt_coverage"
        ):
            return "multiple"

    # Financial statement exceptions
    if kind == "financial_statement":

        if "per share" in metric:
            return (
                "usd per share"
                if currency == "USD"
                else "unverified"
            )

        if metric.startswith(
            "weighted-average shares outstanding"
        ):
            return (
                "thousands of shares"
                if share_unit == "thousands"
                else "unverified"
            )

    # Standard monetary values
    if kind in (
        "financial_statement",
        "financial_calculation"
    ):

        if monetary_unit == "millions" and currency == "USD":
            return "usd millions"

        return "unverified"

    # Default fallback
    return "unverified"



def validate_claim(claim, registry, metadata, argument_ids):
    evidence_id = claim['evidence_id']
    entry = registry.get(evidence_id)
    result = {'claim': claim, 'status': 'verified', 'issues': []}
    failures, unknowns = [], []
    if evidence_id not in argument_ids:
        failures.append('Claim citation is absent from parent argument citations.')
    if entry is None:
        failures.append('Evidence ID does not exist.')
    elif not number(entry.get('value')):
        unknowns.append('Citation does not contain a structured numeric value.')
    else:
        expected = entry['value']
        result['expected_value'] = expected
        if not number(claim['value']) or not math.isclose(claim['value'], expected, rel_tol=1e-9, abs_tol=0.005):
            failures.append('Numerical value differs from registry (tolerance: 0.005).')
        if normalize(claim['metric']) != normalize(entry.get('metric')):
            failures.append('Metric name differs from registry.')
        if claim['period'] != entry.get('period'):
            failures.append('Period differs from registry; use null if absent.')
        unit = expected_unit(entry, metadata)
        result['expected_unit'] = unit
        aliases = {'%': 'percent', 'percentage': 'percent', 'x': 'multiple', 'ratio': 'multiple', 'millions usd': 'usd millions', 'usd million': 'usd millions'}
        actual_unit = normalize(claim['unit'])
        actual_unit = aliases.get(actual_unit, actual_unit)
        if unit == 'unverified':
            if actual_unit != 'unverified':
                failures.append('Claim asserts a unit not verified by the registry.')
            else:
                unknowns.append('Source unit is unverified.')
        elif actual_unit != unit:
            failures.append('Unit differs from registry convention.')
    result['issues'] = failures + unknowns
    result['status'] = 'failed' if failures else 'unverifiable' if unknowns else 'verified'
    return result


def validate_valuation(assumptions, registry, metadata):
    revenue = assumptions['projected_revenue_millions']
    multiple = assumptions['ev_to_revenue_multiple']
    result = {'status': 'unverifiable', 'enterprise_value_usd_millions': None, 'issues': []}
    if any(i not in registry for i in assumptions['evidence_ids']):
        result['status'] = 'failed'
        result['issues'].append('Unknown valuation citation.')
    elif revenue is None or multiple is None:
        result['issues'].append('Incomplete valuation assumptions.')
    elif not all(number(v) and v > 0 for v in (revenue, multiple)):
        result['status'] = 'failed'
        result['issues'].append('Assumptions must be finite positive numbers.')
    elif metadata['financial'].get('monetary_unit') != 'millions' or metadata['financial'].get('currency') != 'USD':
        result['issues'].append('Prospectus monetary units not verified as USD millions; valuation withheld.')
    else:
        ev = revenue * multiple
        if not math.isfinite(ev):
            result['status'] = 'failed'
            result['issues'].append('Valuation overflow.')
        else:
            result['status'] = 'calculated'
            result['enterprise_value_usd_millions'] = round(ev, 2)
            result['issues'].append('Scenario arithmetic only; assumptions are not verified facts.')
    return result


def validate_response(agent_result, context):
    if not verify_evidence_integrity(context):
        raise ValueError('Evidence integrity check failed.')
    if agent_result['evidence_hash'] != context['metadata']['evidence_hash']:
        raise ValueError('Agent response references a different evidence snapshot.')
    evidence = context['evidence']
    registry = evidence['evidence_registry']
    metadata = evidence['source_metadata']
    response = agent_result['response']
    claims, missing = [], set()
    for argument in response['arguments']:
        ids = argument['evidence_ids']
        missing.update(i for i in ids if i not in registry)
        for claim in argument['numerical_claims']:
            checked = validate_claim(claim, registry, metadata, ids)
            checked['argument_title'] = argument['title']
            claims.append(checked)
            if claim['evidence_id'] not in registry:
                missing.add(claim['evidence_id'])
    assumptions = response['valuation_assumptions']
    missing.update(i for i in assumptions['evidence_ids'] if i not in registry)
    counts = Counter(c['status'] for c in claims)
    total = len(claims)
    return {'agent': agent_result['agent'], 'round': agent_result['round'],
            'evidence_hash': agent_result['evidence_hash'], 'claims': claims,
            'invalid_evidence_ids': sorted(missing), 'citations_valid': not missing,
            'summary': {'total_claims': total, 'verified': counts['verified'], 'failed': counts['failed'], 'unverifiable': counts['unverifiable'], 'verification_rate_pct': round(100 * counts['verified'] / total, 2) if total else None},
            'valuation': validate_valuation(assumptions, registry, metadata),
            'limitations': ['Only explicitly structured numerical claims are checked.', 'Narrative entailment and assumption plausibility require qualitative review.', 'No claims does not imply accuracy.']}


def validate_debate(history, context):
    reports = [validate_response(turn, context) for turn in history]
    totals = {}
    for report in reports:
        tally = totals.setdefault(report['agent'], {'total_claims': 0, 'verified': 0, 'failed': 0, 'unverifiable': 0})
        for key in tally:
            tally[key] += report['summary'][key]
    for tally in totals.values():
        n = tally['total_claims']
        tally['verification_rate_pct'] = round(100 * tally['verified'] / n, 2) if n else None
    return {'reports': reports, 'agent_totals': totals}


def main():
    registry = {'CALC_TEST': {'type': 'financial_calculation', 'category': 'revenue_growth', 'metric': '9M2026_YoY', 'value': 1206.17}}
    metadata = {'financial': {'currency': 'USD', 'monetary_unit': None}}
    claim = {'metric': '9M2026_YoY', 'value': 1206.17, 'unit': 'percent', 'period': None, 'evidence_id': 'CALC_TEST'}
    for value, expected in [(1206.17, 'verified'), (1500, 'failed')]:
        result = validate_claim(dict(claim, value=value), registry, metadata, ['CALC_TEST'])
        assert result['status'] == expected
        print(json.dumps(result, indent=2))
    assert validate_claim(dict(claim, evidence_id='UNKNOWN'), registry, metadata, ['UNKNOWN'])['status'] == 'failed'
    print('Synthetic validation tests passed.')


if __name__ == '__main__':
    main()
