
import json
import hashlib
from datetime import datetime, timezone


FINANCIAL_FILE = "financial_evidence.json"
RETRIEVAL_FILE = "retrieval_evidence.json"
COMPARABLE_FILE = "comparable_evidence.json"
OUTPUT_FILE = "debate_evidence.json"


def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_evidence(financial, retrieval, comparables):
    warnings = []

    required_financial_keys = {
        "metadata",
        "financial_statements",
        "financial_analysis"
    }

    required_retrieval_keys = {
        "metadata",
        "themes",
        "selected_chunks"
    }

    required_comparable_keys = {
        "metadata",
        "companies",
        "summary"
    }

    for name, evidence, required in [
        ("Financial", financial, required_financial_keys),
        ("Retrieval", retrieval, required_retrieval_keys),
        ("Comparable", comparables, required_comparable_keys)
    ]:
        missing = required - set(evidence)

        if missing:
            raise ValueError(
                f"{name} evidence missing keys: {missing}"
            )

    if not retrieval["selected_chunks"]:
        raise ValueError("No narrative chunks available.")

    if not comparables["companies"]:
        raise ValueError("No comparable company data available.")

    for theme, details in retrieval["themes"].items():
        for result in details["results"]:
            chunk_id = result["chunk_id"]

            if chunk_id not in retrieval["selected_chunks"]:
                raise ValueError(
                    f"Missing chunk reference: {chunk_id}"
                )

    if financial["metadata"].get("monetary_unit") is None:
        warnings.append(
            "Prospectus monetary units have not been verified."
        )

    if (
        financial["metadata"].get("currency")
        != comparables["metadata"].get("currency")
    ):
        warnings.append(
            "Financial and comparable currencies differ."
        )

    if comparables.get("errors"):
        warnings.append(
            "One or more comparable company requests failed."
        )

    warnings.extend([
        "The supplied prospectus is unverified case-study data.",
        "Comparable companies are valuation reference points, "
        "not direct equivalents.",
        "Narrative retrieval uses keyword relevance and may "
        "omit material disclosures.",
        "Comparable financial reporting periods may differ.",
        "Post-IPO diluted share count and capital structure "
        "must be verified before calculating a price target."
    ])

    return warnings


def build_evidence_registry(financial, retrieval, comparables):
    registry = {}

    for statement, periods in financial[
        "financial_statements"
    ].items():

        for period, metrics in periods.items():

            for metric, value in metrics.items():

                if value is None:
                    continue

                evidence_id = f"FIN_{len(registry) + 1:04d}"

                registry[evidence_id] = {
                    "type": "financial_statement",
                    "statement": statement,
                    "period": period,
                    "metric": metric,
                    "value": value,
                    "source": FINANCIAL_FILE
                }

    for category, metrics in financial[
        "financial_analysis"
    ].items():

        for key, value in metrics.items():

            if isinstance(value, dict):

                for metric, metric_value in value.items():

                    if metric_value is None:
                        continue

                    evidence_id = f"CALC_{len(registry) + 1:04d}"

                    registry[evidence_id] = {
                        "type": "financial_calculation",
                        "category": category,
                        "period": key,
                        "metric": metric,
                        "value": metric_value,
                        "source": FINANCIAL_FILE
                    }

            elif value is not None:

                evidence_id = f"CALC_{len(registry) + 1:04d}"

                registry[evidence_id] = {
                    "type": "financial_calculation",
                    "category": category,
                    "metric": key,
                    "value": value,
                    "source": FINANCIAL_FILE
                }

    for chunk_id, chunk in retrieval[
        "selected_chunks"
    ].items():

        registry[chunk_id] = {
            "type": "narrative",
            "section": chunk["section"],
            "heading": chunk["heading"],
            "source_file": chunk["source_file"],
            "start_word": chunk["start_word"],
            "end_word": chunk["end_word"],
            "themes": chunk["themes"],
            "content": chunk["content"]
        }

    for ticker, company in comparables["companies"].items():

        for group in ["financials", "metrics"]:

            for metric, value in company[group].items():

                if value is None:
                    continue

                evidence_id = f"COMP_{ticker}_{metric}"

                registry[evidence_id] = {
                    "type": "comparable_company",
                    "ticker": ticker,
                    "category": group,
                    "metric": metric,
                    "value": value,
                    "source": COMPARABLE_FILE
                }

    for metric, statistics in comparables["summary"].items():

        for statistic, value in statistics.items():

            if value is None:
                continue

            evidence_id = f"SUMMARY_{metric}_{statistic}"

            registry[evidence_id] = {
                "type": "comparable_summary",
                "metric": metric,
                "statistic": statistic,
                "value": value,
                "source": COMPARABLE_FILE
            }

    return registry


def calculate_evidence_hash(evidence):
    serialized = json.dumps(
        evidence,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def build_debate_context():
    financial = load_json(FINANCIAL_FILE)
    retrieval = load_json(RETRIEVAL_FILE)
    comparables = load_json(COMPARABLE_FILE)

    warnings = validate_evidence(
        financial,
        retrieval,
        comparables
    )

    registry = build_evidence_registry(
        financial,
        retrieval,
        comparables
    )

    evidence = {
        "source_metadata": {
            "financial": financial["metadata"],
            "retrieval": retrieval["metadata"],
            "comparables": comparables["metadata"]
        },
        "investment_themes": retrieval["themes"],
        "evidence_registry": registry,
        "warnings": warnings
    }

    evidence_hash = calculate_evidence_hash(evidence)

    return {
        "metadata": {
            "schema_version": "1.0",
            "company": financial["metadata"]["company"],
            "created_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "evidence_hash": evidence_hash,
            "hash_algorithm": "SHA-256",
            "evidence_count": len(registry),
            "source_files": [
                FINANCIAL_FILE,
                RETRIEVAL_FILE,
                COMPARABLE_FILE
            ]
        },
        "evidence": evidence
    }


def verify_evidence_integrity(context):
    expected_hash = context["metadata"]["evidence_hash"]

    actual_hash = calculate_evidence_hash(
        context["evidence"]
    )

    return expected_hash == actual_hash


def export_context(context, file_path=OUTPUT_FILE):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(
            context,
            f,
            ensure_ascii=False,
            indent=4,
            allow_nan=False
        )


def main():
    print("Building unified debate evidence...")

    context = build_debate_context()

    registry = context["evidence"]["evidence_registry"]

    counts = {}

    for entry in registry.values():
        evidence_type = entry["type"]

        counts[evidence_type] = (
            counts.get(evidence_type, 0) + 1
        )

    print("\n" + "=" * 60)
    print("DEBATE EVIDENCE SUMMARY")
    print("=" * 60)

    for evidence_type, count in counts.items():
        print(f"{evidence_type}: {count}")

    print(f"\nTotal evidence entries: {len(registry)}")

    print("\nEvidence warnings:")

    for warning in context["evidence"]["warnings"]:
        print(f" - {warning}")

    print("\nSHA-256 evidence hash:")
    print(context["metadata"]["evidence_hash"])

    if not verify_evidence_integrity(context):
        raise ValueError("Evidence integrity check failed.")

    export_context(context)

    saved_context = load_json(OUTPUT_FILE)

    if not verify_evidence_integrity(saved_context):
        raise ValueError("Exported evidence integrity check failed.")

    print("\nEvidence integrity verification passed.")
    print("Debate evidence successfully exported.")


if __name__ == "__main__":
    main()
