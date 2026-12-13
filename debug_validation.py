import json
from collections import Counter

with open("debate_results.json", "r", encoding="utf-8") as f:
    results = json.load(f)

issues = Counter()

for turn in results["history"]:

    print(f"\n{turn['agent'].upper()} - Round {turn['round']}")
    print("=" * 50)

    report = turn["financial_validation"]

    for claim in report["claims"]:

        if claim["status"] != "verified":

            print(json.dumps(claim, indent=4))
            issues.update(claim["issues"])

print("\nFAILURE BREAKDOWN")
print("=" * 50)

for issue, count in issues.most_common():
    print(f"{count}x - {issue}")

print("\nTOKEN USAGE")
print(json.dumps(results["usage"], indent=4))