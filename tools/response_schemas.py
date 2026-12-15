
def string_array():
    return {
        "type": "ARRAY",
        "items": {"type": "STRING"}
    }


def object_schema(properties):
    return {
        "type": "OBJECT",
        "properties": properties,
        "required": list(properties.keys())
    }


# Individual numerical claim
NUMERICAL_CLAIM_SCHEMA = object_schema({
    "metric": {"type": "STRING"},
    "value": {"type": "NUMBER"},
    "unit": {
        "type": "STRING",
        "enum": [
            "usd millions",
            "usd per share",
            "thousands of shares",
            "percent",
            "multiple",
            "count",
            "unverified"
        ]
    },
    "period": {
        "type": "STRING",
        "nullable": True
    },
    "evidence_id": {"type": "STRING"}
})


# Individual investment argument
INVESTMENT_ARGUMENT_SCHEMA = object_schema({
    "title": {"type": "STRING"},
    "reasoning": {"type": "STRING"},
    "evidence_ids": string_array(),
    "numerical_claims": {
        "type": "ARRAY",
        "items": NUMERICAL_CLAIM_SCHEMA
    }
})


# Valuation assumptions
VALUATION_SCHEMA = object_schema({
    "projected_revenue_millions": {
        "type": "NUMBER",
        "nullable": True
    },
    "ev_to_revenue_multiple": {
        "type": "NUMBER",
        "nullable": True
    },
    "rationale": {"type": "STRING"},
    "evidence_ids": string_array()
})


# Shared bull and bear response schema
DEBATE_RESPONSE_SCHEMA = object_schema({
    "agent": {
        "type": "STRING",
        "enum": ["bull", "bear"]
    },
    "round": {"type": "INTEGER"},
    "thesis": {"type": "STRING"},
    "arguments": {
        "type": "ARRAY",
        "items": INVESTMENT_ARGUMENT_SCHEMA
    },
    "valuation_assumptions": VALUATION_SCHEMA,
    "counterarguments": string_array(),
    "risks": string_array(),
    "falsification_criteria": string_array(),
    "confidence": {"type": "NUMBER"}
})


# Individual judge scoring categories
SCORE_SCHEMA = object_schema({
    "evidence_quality": {"type": "NUMBER"},
    "financial_accuracy": {"type": "NUMBER"},
    "logical_reasoning": {"type": "NUMBER"},
    "valuation_justification": {"type": "NUMBER"},
    "counterargument_effectiveness": {"type": "NUMBER"}
})


# Judge response schema
JUDGE_RESPONSE_SCHEMA = object_schema({
    "agent": {
        "type": "STRING",
        "enum": ["judge"]
    },
    "bull_scores": SCORE_SCHEMA,
    "bear_scores": SCORE_SCHEMA,
    "bull_strengths": string_array(),
    "bull_weaknesses": string_array(),
    "bear_strengths": string_array(),
    "bear_weaknesses": string_array(),
    "unresolved_questions": string_array(),
    "conclusion": {"type": "STRING"},
    "confidence": {"type": "NUMBER"}
})
