import json


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def optimize_evidence(evidence, history=(), chunks_per_theme=2):
    if chunks_per_theme < 1:
        raise ValueError('chunks_per_theme must be positive')
    registry = evidence['evidence_registry']
    selected = {key for key, entry in registry.items() if entry['type'] != 'narrative'}
    for theme in evidence['investment_themes'].values():
        ranked = sorted(theme['results'], key=lambda x: x['relevance_score'], reverse=True)
        selected.update(item['chunk_id'] for item in ranked[:chunks_per_theme])
    # Preserve every previously cited passage for rebuttal and judging.
    for turn in history:
        response = turn['response']
        for argument in response.get('arguments', []):
            selected.update(argument.get('evidence_ids', []))
            selected.update(c.get('evidence_id') for c in argument.get('numerical_claims', []))
        selected.update(response.get('valuation_assumptions', {}).get('evidence_ids', []))
    return {
        'source_metadata': evidence['source_metadata'],
        'warnings': evidence['warnings'],
        'investment_themes': list(evidence['investment_themes']),
        'evidence_registry': {k: v for k, v in registry.items() if k in selected},
        'prompt_scope': 'Selected narrative passages plus all structured evidence; omitted passages may contain material disclosures.'
    }


def optimize_history(history):
    return [{'agent': t['agent'], 'round': t['round'], 'response': t['response'],
             'financial_validation': t.get('financial_validation', {})} for t in history]


def main():
    with open('debate_evidence.json', encoding='utf-8') as f:
        evidence = json.load(f)['evidence']
    optimized = optimize_evidence(evidence)
    before = len(json.dumps(evidence, ensure_ascii=False))
    after = len(compact_json(optimized))
    print(f'Original evidence characters: {before:,}')
    print(f'Optimized evidence characters: {after:,}')
    print(f'Character reduction: {100*(1-after/before):.1f}%')
    print(f'Registry entries: {len(evidence["evidence_registry"])} -> {len(optimized["evidence_registry"])}')
    print('Character counts are not token counts. No API calls made.')


if __name__ == '__main__':
    main()
