import os
import json
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors


load_dotenv()

MAX_RETRIES = 3
RETRY_DELAY = 5


class GeminiClient:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")
        self.model = os.getenv("GEMINI_MODEL")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY was not found in the .env file."
            )

        if not self.model:
            raise ValueError(
                "GEMINI_MODEL was not found in the .env file."
            )

        self.client = genai.Client(api_key=api_key)

    def generate(
        self,
        prompt,
        system_instruction=None,
        temperature=0.3,
        json_output=False
    ):

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            response_mime_type=(
                "application/json"
                if json_output
                else "text/plain"
            )
        )

        for attempt in range(MAX_RETRIES):

            try:

                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config
                )

                if not response.text:
                    raise ValueError(
                        "Gemini returned an empty response."
                    )

                result = {
                    "model": self.model,
                    "content": response.text,
                    "usage": self.extract_usage(response)
                }

                if json_output:
                    result["parsed_content"] = json.loads(
                        response.text
                    )

                return result

            except errors.APIError as error:

                status_code = getattr(error, "code", None)

                retryable = status_code in [
                    429, 500, 502, 503, 504
                ]

                if not retryable or attempt == MAX_RETRIES - 1:
                    raise

                delay = RETRY_DELAY * (2 ** attempt)

                print(
                    f"Temporary API error: {status_code}. "
                    f"Retrying in {delay} seconds..."
                )

                time.sleep(delay)

    @staticmethod
    def extract_usage(response):

        usage = response.usage_metadata

        if usage is None:
            return {}

        return {
            "prompt_tokens": usage.prompt_token_count,
            "response_tokens": usage.candidates_token_count,
            "total_tokens": usage.total_token_count
        }

    def count_tokens(self, text):

        response = self.client.models.count_tokens(
            model=self.model,
            contents=text
        )

        return response.total_tokens


def main():

    print("Initializing Gemini client...")

    client = GeminiClient()

    system_instruction = (
        "You are a financial analysis assistant. "
        "Use only the supplied information. "
        "Do not invent financial data."
    )

    prompt = """
    A hypothetical company reported:

    Previous-year revenue: $100 million
    Current-year revenue: $150 million
    Current-year operating expenses: $180 million

    Calculate revenue growth, operating income,
    and operating margin.

    Return a JSON object with these fields:

    revenue_growth_pct
    operating_income_millions
    operating_margin_pct
    explanation
    """

    print("\nSending test request...")

    result = client.generate(
        prompt=prompt,
        system_instruction=system_instruction,
        temperature=0.1,
        json_output=True
    )

    print("\n" + "=" * 60)
    print("GEMINI API TEST")
    print("=" * 60)

    print("\nModel:", result["model"])

    print("\nResponse:")

    print(
        json.dumps(
            result["parsed_content"],
            indent=4
        )
    )

    print("\nToken usage:")

    for key, value in result["usage"].items():
        print(f"{key}: {value}")

    print("\nGemini API connection successful.")


if __name__ == "__main__":
    main()
