import json
import time
from datetime import datetime, timezone
from pathlib import Path

from agents import BullAgent, BearAgent, JudgeAgent, load_debate_evidence
from gemini_client import GeminiClient
from validator import validate_response, validate_debate

OUTPUT_FILE = 'debate_results.json'
ROUNDS = 3


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def export_results(results, file_path=OUTPUT_FILE):
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w', encoding='utf-8') as f:
        json.dump(results, f, indent=4, ensure_ascii=False, allow_nan=False)
    temporary.replace(path)


def summarize_usage(history, judgment=None):
    totals = {}
    turns = history + ([judgment] if judgment is not None else [])
    for key in ('prompt_tokens', 'response_tokens', 'total_tokens'):
        values = [turn.get('usage', {}).get(key) for turn in turns]
        known = [v for v in values if type(v) is int and v >= 0]
        totals[key] = sum(known) if known else None
        totals[key + '_reported_requests'] = len(known)
    totals['successful_generation_requests'] = len(turns)
    return totals


def run_debate(context=None, client=None, output_file=OUTPUT_FILE, progress=print):
    context = load_debate_evidence() if context is None else context
    client = GeminiClient() if client is None else client
    bull, bear, judge = BullAgent(client), BearAgent(client), JudgeAgent(client)
    start = time.perf_counter()
    history = []
    results = {
        'metadata': {'company': context['metadata']['company'],
                     'evidence_hash': context['metadata']['evidence_hash'],
                     'started_at_utc': utc_now(), 'rounds': ROUNDS,
                     'status': 'running'},
        'history': history, 'validation': None, 'judge': None,
        'usage': {}, 'warnings': context['evidence']['warnings']
    }

    def checkpoint():
        results['usage'] = summarize_usage(history, results['judge'])
        results['metadata']['elapsed_seconds'] = round(time.perf_counter() - start, 2)
        export_results(results, output_file)

    checkpoint()
    try:
        for round_number in range(1, ROUNDS + 1):
            # Both opening arguments are independent; subsequent turns see prior turns.
            for agent in (bull, bear):
                progress(f'Round {round_number}/{ROUNDS}: {agent.name.upper()} generating...')
                prior = [] if round_number == 1 else history
                turn_start = time.perf_counter()
                turn = agent.respond(context, round_number, prior)
                turn['elapsed_seconds'] = round(time.perf_counter() - turn_start, 2)
                report = validate_response(turn, context)
                turn['financial_validation'] = report
                history.append(turn)
                results['validation'] = validate_debate(history, context)
                checkpoint()
                summary = report['summary']
                progress(f"  Verified: {summary['verified']} | Failed: {summary['failed']} | Unverifiable: {summary['unverifiable']}")
        progress('Judge evaluating the complete debate...')
        turn_start = time.perf_counter()
        judgment = judge.evaluate(context, history, results['validation'])
        judgment['elapsed_seconds'] = round(time.perf_counter() - turn_start, 2)
        results['judge'] = judgment
        results['metadata']['status'] = 'complete'
    except (Exception, KeyboardInterrupt) as exc:
        results['metadata']['status'] = 'failed'
        # Avoid persisting exception text that could contain sensitive API details.
        results['metadata']['error_type'] = type(exc).__name__
        raise
    finally:
        results['metadata']['finished_at_utc'] = utc_now()
        checkpoint()
    return results


def main():
    results = run_debate()
    scores = results['judge']['scores']
    print('\nDEBATE RESULTS')
    print(f"Bull: {scores['bull']}/10")
    print(f"Bear: {scores['bear']}/10")
    print(f"Winner: {scores['winner']}")
    print(json.dumps(results['validation']['agent_totals'], indent=2))
    print(json.dumps(results['usage'], indent=2))
    print(f"Elapsed: {results['metadata']['elapsed_seconds']} seconds")
    print(f'Saved to {OUTPUT_FILE}')


if __name__ == '__main__':
    main()
