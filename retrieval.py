
import json
import re
import math
from collections import Counter


CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
CHUNKS_PER_THEME = 5

INVESTMENT_THEMES = {
    "revenue_growth": [
        "revenue", "growth", "customers", "retention",
        "demand", "subscription", "enterprise", "sales"
    ],
    "profitability": [
        "profitability", "margin", "operating loss",
        "expenses", "operating income", "efficiency"
    ],
    "infrastructure": [
        "compute", "infrastructure", "data centers",
        "capital expenditures", "cloud", "capacity",
        "training", "inference"
    ],
    "competition": [
        "competition", "competitors", "market share",
        "competitive advantage", "pricing",
        "differentiation", "open source"
    ],
    "liquidity": [
        "liquidity", "cash flow", "cash equivalents",
        "debt", "financing", "working capital",
        "capital requirements"
    ],
    "valuation_and_dilution": [
        "valuation", "dilution", "shares outstanding",
        "offering price", "capitalization",
        "convertible notes", "stockholders"
    ]
}


def load_narrative_evidence(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def chunk_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be nonnegative and smaller than chunk size."
        )

    words = text.split()
    stride = chunk_size - overlap
    chunks = []

    for start in range(0, len(words), stride):

        end = min(start + chunk_size, len(words))
        chunk_words = words[start:end]

        chunks.append({
            "start_word": start,
            "end_word": end,
            "word_count": len(chunk_words),
            "content": " ".join(chunk_words)
        })

        if end == len(words):
            break

    return chunks


def build_chunk_index(narrative_evidence):
    chunk_index = []

    source_file = narrative_evidence["metadata"]["source_file"]

    for section_key, section in narrative_evidence["sections"].items():

        chunks = chunk_text(section["content"])

        for i, chunk in enumerate(chunks, start=1):

            chunk_index.append({
                "chunk_id": f"{section_key}_{i:03d}",
                "section": section_key,
                "heading": section["heading"],
                "source_file": source_file,
                "start_word": chunk["start_word"],
                "end_word": chunk["end_word"],
                "word_count": chunk["word_count"],
                "content": chunk["content"]
            })

    return chunk_index


def tokenize(text):
    return re.findall(r"\b\w+\b", text.lower())


def calculate_relevance(chunk, keywords):
    content = chunk["content"].lower()

    tokens = tokenize(content)
    token_counts = Counter(tokens)

    score = 0.0
    matched_keywords = []

    for keyword in keywords:

        keyword = keyword.lower()

        if " " in keyword:
            pattern = r"\b" + re.escape(keyword) + r"\b"
            occurrences = len(re.findall(pattern, content))
        else:
            occurrences = token_counts.get(keyword, 0)

        if occurrences > 0:
            score += 1 + math.log(occurrences)
            matched_keywords.append(keyword)

    return {
        "score": round(score, 4),
        "matched_keywords": matched_keywords
    }


def retrieve_relevant_chunks(chunk_index, keywords, top_k=5):

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    ranked_chunks = []

    for chunk in chunk_index:

        relevance = calculate_relevance(chunk, keywords)

        if relevance["score"] > 0:

            ranked_chunks.append({
                **chunk,
                "relevance_score": relevance["score"],
                "matched_keywords": relevance["matched_keywords"]
            })

    ranked_chunks.sort(
        key=lambda chunk: chunk["relevance_score"],
        reverse=True
    )

    return ranked_chunks[:top_k]


def build_retrieval_evidence(chunk_index):
    themes = {}
    selected_chunks = {}

    for theme, keywords in INVESTMENT_THEMES.items():

        relevant_chunks = retrieve_relevant_chunks(
            chunk_index,
            keywords,
            top_k=CHUNKS_PER_THEME
        )

        themes[theme] = {
            "keywords": keywords,
            "chunk_count": len(relevant_chunks),
            "results": [
                {
                    "chunk_id": chunk["chunk_id"],
                    "relevance_score": chunk["relevance_score"],
                    "matched_keywords": chunk["matched_keywords"]
                }
                for chunk in relevant_chunks
            ]
        }

        for chunk in relevant_chunks:

            chunk_id = chunk["chunk_id"]

            if chunk_id not in selected_chunks:

                selected_chunks[chunk_id] = {
                    "chunk_id": chunk_id,
                    "section": chunk["section"],
                    "heading": chunk["heading"],
                    "source_file": chunk["source_file"],
                    "start_word": chunk["start_word"],
                    "end_word": chunk["end_word"],
                    "word_count": chunk["word_count"],
                    "content": chunk["content"],
                    "themes": []
                }

            selected_chunks[chunk_id]["themes"].append(theme)

    return {
        "metadata": {
            "chunk_size": CHUNK_SIZE,
            "chunk_overlap": CHUNK_OVERLAP,
            "chunks_per_theme": CHUNKS_PER_THEME,
            "total_indexed_chunks": len(chunk_index),
            "selected_chunk_count": len(selected_chunks),
            "selected_word_count": sum(
                chunk["word_count"]
                for chunk in selected_chunks.values()
            )
        },
        "themes": themes,
        "selected_chunks": selected_chunks
    }


def validate_chunk_index(chunk_index, narrative_evidence):

    chunk_ids = [
        chunk["chunk_id"]
        for chunk in chunk_index
    ]

    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("Duplicate chunk IDs detected.")

    indexed_sections = set()

    for chunk in chunk_index:

        section_key = chunk["section"]
        indexed_sections.add(section_key)

        source_words = (
            narrative_evidence["sections"][section_key]["content"]
            .split()
        )

        start = chunk["start_word"]
        end = chunk["end_word"]

        if not 0 <= start < end <= len(source_words):
            raise ValueError(
                f"Invalid boundaries: {chunk['chunk_id']}"
            )

        expected_content = " ".join(source_words[start:end])

        if chunk["content"] != expected_content:
            raise ValueError(
                f"Source mismatch: {chunk['chunk_id']}"
            )

        if chunk["word_count"] != end - start:
            raise ValueError(
                f"Word count mismatch: {chunk['chunk_id']}"
            )

        if chunk["word_count"] > CHUNK_SIZE:
            raise ValueError(
                f"Chunk exceeds size limit: {chunk['chunk_id']}"
            )

    expected_sections = set(narrative_evidence["sections"])

    if indexed_sections != expected_sections:
        raise ValueError("One or more sections were not indexed.")

    return True


def export_json(data, file_path):

    with open(file_path, "w", encoding="utf-8") as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4,
            allow_nan=False
        )


def main():

    print("Loading narrative evidence...")

    narrative_evidence = load_narrative_evidence(
        "narrative_evidence.json"
    )

    print("Building chunk index...")

    chunk_index = build_chunk_index(narrative_evidence)

    print("\n" + "=" * 60)
    print("CHUNK INDEX SUMMARY")
    print("=" * 60)

    section_counts = Counter(
        chunk["section"]
        for chunk in chunk_index
    )

    for section, count in section_counts.items():
        print(f"{section}: {count} chunks")

    print(f"\nTotal indexed chunks: {len(chunk_index)}")

    validate_chunk_index(
        chunk_index,
        narrative_evidence
    )

    print("Chunk index validation passed.")

    export_json(chunk_index, "chunk_index.json")

    print("\nRetrieving investment evidence...")

    retrieval_evidence = build_retrieval_evidence(
        chunk_index
    )

    print("\n" + "=" * 60)
    print("RETRIEVAL RESULTS")
    print("=" * 60)

    for theme, results in retrieval_evidence["themes"].items():

        print(f"\nTheme: {theme}")
        print(f"Selected chunks: {results['chunk_count']}")

        for result in results["results"]:

            print(
                f"  {result['chunk_id']} | "
                f"Score: {result['relevance_score']} | "
                f"Keywords: {', '.join(result['matched_keywords'])}"
            )

    metadata = retrieval_evidence["metadata"]

    original_words = narrative_evidence["metadata"][
        "total_word_count"
    ]

    selected_words = metadata["selected_word_count"]

    reduction = (
        (1 - selected_words / original_words) * 100
        if original_words > 0
        else 0
    )

    print("\n" + "=" * 60)
    print("EVIDENCE SELECTION SUMMARY")
    print("=" * 60)

    print(f"Original words: {original_words:,}")
    print(f"Indexed chunks: {len(chunk_index)}")
    print(f"Selected chunks: {metadata['selected_chunk_count']}")
    print(f"Selected words: {selected_words:,}")
    print(f"Word count reduction: {reduction:.2f}%")

    export_json(
        retrieval_evidence,
        "retrieval_evidence.json"
    )

    print("\nChunk index successfully exported.")
    print("Retrieval evidence successfully exported.")


if __name__ == "__main__":
    main()
