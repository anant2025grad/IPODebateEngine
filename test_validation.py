
import json

from validator import validate_response


with open("debate_evidence.json", encoding="utf-8") as f:
    context = json.load(f)

with open("debate_results.json", encoding="utf-8") as f:
    results = json.load(f)


for turn in results["history"]:

    previous = turn["financial_validation"]["summary"]

    updated = validate_response(turn, context)

    print(f"\n{turn['agent'].upper()} - Round {turn['round']}")
    print("=" * 50)

    print("\nPrevious validation:")
    print(json.dumps(previous, indent=4))

    print("\nUpdated validation:")
    print(json.dumps(updated["summary"], indent=4))

    print("\nIndividual claims:")

    for claim in updated["claims"]:

        print(
            f"{claim['claim']['metric']}: "
            f"{claim['status'].upper()}"
        )

        for issue in claim["issues"]:
            print(f"  - {issue}")

print("\nValidation test complete.")
print("No Gemini API requests were made.")
