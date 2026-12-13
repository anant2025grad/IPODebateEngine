
import json

from agents import BullAgent, load_debate_evidence
from gemini_client import GeminiClient


context = load_debate_evidence()

client = GeminiClient()
bull = BullAgent(client=client)

prompt = bull.build_prompt(
    context=context,
    round_number=1,
    history=[]
)

token_count = client.count_tokens(prompt)

original_tokens = 52281

reduction = (
    (original_tokens - token_count)
    / original_tokens
) * 100

print("\nCONTEXT OPTIMIZATION BENCHMARK")
print("=" * 45)

print(f"Previous input tokens: {original_tokens:,}")
print(f"Optimized prompt tokens: {token_count:,}")
print(f"Approximate reduction: {reduction:.2f}%")
