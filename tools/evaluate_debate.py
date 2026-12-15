
import json
from pathlib import Path
from collections import Counter, defaultdict


ROOT = Path(__file__).resolve().parents[1]
RESULTS_FILE = ROOT / "debate_results.json"

BASELINE_PROMPT_TOKENS = 52281


def load_results():
    if not RESULTS_FILE.exists():
        raise FileNotFoundError(
            "No debate results found. Run debate.py first."
        )

    with RESULTS_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def percentage(numerator, denominator):
    return (
        numerator / denominator * 100
        if denominator else 0
    )


def evaluate_validation(history):

    totals = Counter()
    agent_totals = defaultdict(Counter)
    failure_reasons = Counter()
    citations = set()

    for turn in history:

        agent = turn["agent"]
        report = turn.get("financial_validation", {})

        for item in report.get("claims", []):

            status = item["status"]

            totals[status] += 1
            agent_totals[agent][status] += 1

            if status != "verified":
                failure_reasons.update(
                    item.get("issues", [])
                )

        response = turn.get("response", {})

        for argument in response.get("arguments", []):
            citations.update(
                argument.get("evidence_ids", [])
            )

        citations.update(
            response.get(
                "valuation_assumptions", {}
            ).get("evidence_ids", [])
        )

    return {
        "totals": totals,
        "agent_totals": agent_totals,
        "failure_reasons": failure_reasons,
        "unique_evidence_ids": len(citations)
    }


def print_validation_report(validation):

    totals = validation["totals"]

    verified = totals["verified"]
    failed = totals["failed"]
    unverifiable = totals["unverifiable"]

    total = sum(totals.values())

    print("\nFINANCIAL VALIDATION")
    print("=" * 55)

    print(f"Total numerical claims: {total}")
    print(f"Verified:               {verified}")
    print(f"Failed:                 {failed}")
    print(f"Unverifiable:           {unverifiable}")

    print(
        f"Overall verification rate: "
        f"{percentage(verified, total):.2f}%"
    )

    print(
        f"Verifiable claim accuracy: "
        f"{percentage(verified, verified + failed):.2f}%"
    )

    print(
        f"Verification coverage: "
        f"{percentage(verified + failed, total):.2f}%"
    )

    print(
        f"Unique cited evidence IDs: "
        f"{validation['unique_evidence_ids']}"
    )

    print("\nAGENT PERFORMANCE")
    print("=" * 55)

    for agent, counts in validation["agent_totals"].items():

        total = sum(counts.values())

        print(f"\n{agent.upper()}")
        print(f"  Claims:       {total}")
        print(f"  Verified:     {counts['verified']}")
        print(f"  Failed:       {counts['failed']}")
        print(f"  Unverifiable: {counts['unverifiable']}")

        print(
            f"  Verification: "
            f"{percentage(counts['verified'], total):.2f}%"
        )

    print("\nVALIDATION ISSUES")
    print("=" * 55)

    if not validation["failure_reasons"]:
        print("No validation issues reported.")

    for reason, count in (
        validation["failure_reasons"].most_common()
    ):
        print(f"{count}x - {reason}")


def print_usage_report(results):

    usage = results.get("usage", {})
    history = results.get("history", [])

    print("\nAPI PERFORMANCE")
    print("=" * 55)

    print(
        f"Successful generation requests: "
        f"{usage.get('successful_generation_requests', 0)}"
    )

    print(
        f"Reported input tokens: "
        f"{usage.get('prompt_tokens', 0):,}"
    )

    print(
        f"Reported output tokens: "
        f"{usage.get('response_tokens', 0):,}"
    )

    print(
        f"Reported total tokens: "
        f"{usage.get('total_tokens', 0):,}"
    )

    if history:

        opening_tokens = history[0].get(
            "usage", {}
        ).get("prompt_tokens")

        if opening_tokens is not None:

            reduction = (
                (BASELINE_PROMPT_TOKENS - opening_tokens)
                / BASELINE_PROMPT_TOKENS
            ) * 100

            print("\nCONTEXT OPTIMIZATION")
            print("=" * 55)

            print(
                f"Original opening prompt: "
                f"{BASELINE_PROMPT_TOKENS:,}"
            )

            print(
                f"Optimized opening prompt: "
                f"{opening_tokens:,}"
            )

            print(f"Input token reduction: {reduction:.2f}%")


def print_judge_report(results):

    judge = results.get("judge") or {}
    response = judge.get("response", {})

    print("\nJUDGE EVALUATION")
    print("=" * 55)

    if not response:
        print("Judge evaluation unavailable.")
        return

    bull_scores = response.get("bull_scores", {})
    bear_scores = response.get("bear_scores", {})

    print(f"{'Category':<30}{'Bull':>10}{'Bear':>10}")

    for category in bull_scores:

        print(
            f"{category:<30}"
            f"{bull_scores[category]:>10}"
            f"{bear_scores.get(category, 'N/A'):>10}"
        )

    print(f"\nConfidence: {response.get('confidence', 'N/A')}")
    print(f"\nConclusion:\n{response.get('conclusion', 'N/A')}")


def main():

    results = load_results()

    metadata = results.get("metadata", {})
    history = results.get("history", [])

    print("IPO DEBATE ENGINE — PERFORMANCE REPORT")
    print("=" * 55)

    print(f"Company: {metadata.get('company', 'Unknown')}")
    print(f"Status: {metadata.get('status', 'Unknown')}")
    print(f"Rounds configured: {metadata.get('rounds', 0)}")
    print(f"Completed agent turns: {len(history)}")

    print(
        f"Elapsed seconds: "
        f"{metadata.get('elapsed_seconds', 'N/A')}"
    )

    print(
        f"Resume count: "
        f"{metadata.get('resume_count', 0)}"
    )

    validation = evaluate_validation(history)

    print_validation_report(validation)
    print_usage_report(results)
    print_judge_report(results)

    print("\nPerformance report complete.")
    print("No API requests were made.")


if __name__ == "__main__":
    main()
