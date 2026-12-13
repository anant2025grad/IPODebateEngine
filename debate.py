import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from agents import BullAgent, BearAgent, JudgeAgent, load_debate_evidence
from gemini_client import GeminiClient
from debate_context import verify_evidence_integrity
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


def run_debate(context=None, client=None, output_file=OUTPUT_FILE, progress=print, fresh=False):
    context = load_debate_evidence() if context is None else context
    if not verify_evidence_integrity(context):
        raise ValueError('Evidence integrity check failed.')
    evidence_hash = context['metadata']['evidence_hash']
    path = Path(output_file)
    schedule = [(r, name) for r in range(1, ROUNDS + 1) for name in ('bull', 'bear')]
    start = time.perf_counter()
    previous_elapsed = 0
    if path.exists() and not fresh:
        with path.open(encoding='utf-8') as f:
            results = json.load(f)
        meta = results['metadata']
        history = results['history']
        if meta['evidence_hash'] != evidence_hash or meta['rounds'] != ROUNDS:
            raise ValueError('Checkpoint evidence or round count differs. Use --fresh to start a new debate.')
        if meta['status'] not in ('running', 'failed', 'complete'):
            raise ValueError('Unknown checkpoint status.')
        if len(history) > len(schedule):
            raise ValueError('Checkpoint contains too many turns.')
        for turn, (r, name) in zip(history, schedule):
            if (turn['round'], turn['agent']) != (r, name) or turn['evidence_hash'] != evidence_hash:
                raise ValueError('Checkpoint turn order or evidence hash is invalid.')
        if meta['status'] == 'complete':
            if len(history) != len(schedule) or not results.get('judge') or results['judge']['evidence_hash'] != evidence_hash:
                raise ValueError('Incomplete or inconsistent completed checkpoint.')
            progress('Debate already complete. Use --fresh for a new run.')
            return results
        if results.get('judge') is not None:
            raise ValueError('Unexpected judgment in incomplete checkpoint.')
        previous_elapsed = float(meta.get('elapsed_seconds', 0))
        for turn in history:
            turn['financial_validation'] = validate_response(turn, context)
        results['validation'] = validate_debate(history, context)
        meta['resume_count'] = meta.get('resume_count', 0) + 1
        meta['last_resumed_at_utc'] = utc_now()
        meta.pop('error_type', None)
        meta.pop('finished_at_utc', None)
        meta['status'] = 'running'
        progress(f'Resuming: {len(history)}/{len(schedule)} turns recovered.')
    else:
        history = []
        results = {
            'metadata': {'company': context['metadata']['company'],
                         'evidence_hash': evidence_hash,
                         'started_at_utc': utc_now(), 'rounds': ROUNDS,
                         'status': 'running', 'resume_count': 0},
            'history': history, 'validation': None, 'judge': None,
            'usage': {}, 'warnings': context['evidence']['warnings']
        }
        if path.exists():
            import shutil
            backup_dir = path.parent / 'backups'
            backup = backup_dir / (f'{path.stem}.backup_{time.time_ns()}{path.suffix}')
            shutil.copy2(path,backup)
            progress(f'Previous checkpoint backed up to {backup}')

    def checkpoint():
        results['usage'] = summarize_usage(history, results['judge'])
        results['metadata']['elapsed_seconds'] = round(previous_elapsed + time.perf_counter() - start, 2)
        export_results(results, output_file)

    checkpoint()
    try:
        client = GeminiClient() if client is None else client
        agents = {'bull': BullAgent(client), 'bear': BearAgent(client)}
        judge = JudgeAgent(client)
        for round_number, name in schedule[len(history):]:
            progress(f'Round {round_number}/{ROUNDS}: {name.upper()} generating...')
            prior = [] if round_number == 1 else history
            turn_start = time.perf_counter()
            turn = agents[name].respond(context, round_number, prior)
            turn['elapsed_seconds'] = round(time.perf_counter() - turn_start, 2)
            if (turn['round'], turn['agent']) != (round_number, name):
                raise ValueError('Unexpected agent or round in response.')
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
        if judgment['evidence_hash'] != evidence_hash:
            raise ValueError('Judgment references a different evidence snapshot.')
        judgment['elapsed_seconds'] = round(time.perf_counter() - turn_start, 2)
        results['judge'] = judgment
        results['metadata']['status'] = 'complete'
    except (Exception, KeyboardInterrupt) as exc:
        results['metadata']['status'] = 'failed'
        results['metadata']['error_type'] = type(exc).__name__
        raise
    finally:
        results['metadata']['finished_at_utc'] = utc_now()
        checkpoint()
    return results


def main():
    parser = argparse.ArgumentParser(description="Run or resume an IPO debate.")
    parser.add_argument("--fresh", action="store_true", help="Back up the existing checkpoint and start over.")
    args = parser.parse_args()
    results = run_debate(fresh=args.fresh)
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
