
import json

from google.genai import types

from gemini_client import GeminiClient
from tools.response_schemas import (
    DEBATE_RESPONSE_SCHEMA,
    JUDGE_RESPONSE_SCHEMA
)


def main():

    print("STRUCTURED OUTPUT TEST")
    print("=" * 50)

    # Check SDK schema compatibility locally
    for name, schema in (
        ("Debate", DEBATE_RESPONSE_SCHEMA),
        ("Judge", JUDGE_RESPONSE_SCHEMA)
    ):
        types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema
        )

        print(f"{name} schema configuration: PASS")

    client = GeminiClient()

    prompt = """
    You are the bull agent in round 1 of a fictional
    investment debate.

    The fictional company has revenue of USD 100 million
    in FY2025, recorded under evidence ID FIN_TEST_001.

    Produce one short investment argument containing
    one numerical claim referencing that evidence.

    Use null for unknown valuation assumptions.
    Use empty lists where appropriate.
    Set confidence to 0.8.
    """

    result = client.generate(
        prompt=prompt,
        temperature=0.1,
        json_output=True,
        response_schema=DEBATE_RESPONSE_SCHEMA
    )

    response = result["parsed_content"]

    assert response["agent"] == "bull"
    assert response["round"] == 1
    assert len(response["arguments"]) == 1

    claim = response["arguments"][0]["numerical_claims"][0]

    assert claim["value"] == 100
    assert claim["unit"] == "usd millions"
    assert claim["evidence_id"] == "FIN_TEST_001"

    print("\nGENERATED RESPONSE")
    print(json.dumps(response, indent=4))

    print("\nTOKEN USAGE")
    print(json.dumps(result["usage"], indent=4))

    print("\nStructured output test: PASS")


if __name__ == "__main__":
    main()
