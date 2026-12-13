
import os
import json
import time
import re

from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors


load_dotenv()

MAX_RETRIES = 5
RETRY_DELAY = 5
MIN_REQUEST_INTERVAL = 30
MAX_OUTPUT_TOKENS = 8192


class GeminiClient:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")
        self.model = os.getenv("GEMINI_MODEL")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing.")

        if not self.model:
            raise ValueError("GEMINI_MODEL is missing.")

        self.client = genai.Client(api_key=api_key)
        self.last_request_time = None

    def wait_for_rate_limit(self):

        if self.last_request_time is not None:

            elapsed = time.monotonic() - self.last_request_time
            remaining = MIN_REQUEST_INTERVAL - elapsed

            if remaining > 0:
                print(
                    f"Rate limit protection: "
                    f"waiting {remaining:.1f}s"
                )
                time.sleep(remaining)

        self.last_request_time = time.monotonic()

    @staticmethod
    def get_retry_delay(error, attempt):

        message = str(error)

        match = re.search(
            r"retry in\s+([\d.]+)\s*s",
            message,
            re.IGNORECASE
        )

        if match:
            return max(
                RETRY_DELAY * (2 ** attempt),
                float(match.group(1)) + 2
            )

        if getattr(error, "code", None) == 429:
            return max(
                60,
                RETRY_DELAY * (2 ** attempt)
            )

        return RETRY_DELAY * (2 ** attempt)

    @staticmethod
    def parse_json(text):

        text = text.strip()

        # Remove Markdown fences if present.
        text = re.sub(
            r"^```(?:json)?\s*",
            "",
            text,
            flags=re.IGNORECASE
        )

        text = re.sub(
            r"\s*```$",
            "",
            text
        )

        result = json.loads(text)

        if not isinstance(result, dict):
            raise ValueError(
                "Expected a JSON object."
            )

        return result

    @staticmethod
    def save_invalid_response(text, attempt):

        directory = Path("logs")
        directory.mkdir(exist_ok=True)

        file_path = directory / (
            f"invalid_response_{time.time_ns()}_{attempt}.txt"
        )

        file_path.write_text(
            text,
            encoding="utf-8"
        )

        print(f"Invalid response saved to {file_path}")

    @staticmethod
    def get_finish_reason(response):

        candidates = response.candidates or []

        if not candidates:
            return None

        return str(candidates[0].finish_reason)

    def generate(
        self,
        prompt,
        system_instruction=None,
        temperature=0.3,
        json_output=False,
        response_schema=None
    ):

        current_prompt = prompt

        for attempt in range(MAX_RETRIES):

            config_options = {
                "system_instruction": system_instruction,
                "temperature": temperature,
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "response_mime_type": (
                    "application/json"
                    if json_output
                    else "text/plain"
                )
            }

            if json_output and response_schema is not None:
                config_options["response_schema"] = response_schema

            config = types.GenerateContentConfig(
                **config_options
            )

            try:

                self.wait_for_rate_limit()

                response = self.client.models.generate_content(
                    model=self.model,
                    contents=current_prompt,
                    config=config
                )

                finish_reason = self.get_finish_reason(response)

                text = response.text or ""

                try:

                    if not text.strip():
                        raise ValueError("Empty response.")

                    if (
                        finish_reason
                        and "MAX_TOKENS" in finish_reason
                    ):
                        raise ValueError(
                            "Response exceeded output token limit."
                        )

                    parsed_content = (
                        self.parse_json(text)
                        if json_output
                        else None
                    )

                except (json.JSONDecodeError, ValueError) as error:

                    print(
                        f"Invalid response on attempt "
                        f"{attempt + 1}/{MAX_RETRIES}: {error}"
                    )

                    print(f"Finish reason: {finish_reason}")

                    self.save_invalid_response(
                        text,
                        attempt + 1
                    )

                    if attempt == MAX_RETRIES - 1:
                        raise

                    current_prompt = prompt + """

RESPONSE CORRECTION:
The previous response was invalid or incomplete.
Return a complete, concise JSON object matching
the requested structure.

Use double quotes around all property names.
Do not include comments or trailing commas.
Limit unnecessary explanation.
Do not include Markdown formatting.
"""

                    continue

                result = {
                    "model": self.model,
                    "content": text,
                    "usage": self.extract_usage(response),
                    "finish_reason": finish_reason
                }

                if json_output:
                    result["parsed_content"] = parsed_content

                return result

            except errors.APIError as error:

                status_code = getattr(error, "code", None)

                retryable = status_code in [
                    429, 500, 502, 503, 504
                ]

                if (
                    not retryable
                    or attempt == MAX_RETRIES - 1
                ):
                    raise

                delay = self.get_retry_delay(
                    error,
                    attempt
                )

                print(
                    f"Temporary API error: {status_code}. "
                    f"Retrying in {delay:.1f}s..."
                )

                time.sleep(delay)

        raise RuntimeError("Gemini generation failed.")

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

    client = GeminiClient()

    result = client.generate(
        prompt="""
        A hypothetical company reported revenue of
        $100 million last year and $150 million this year.

        Return a JSON object containing:
        - revenue_growth_pct
        - explanation
        """,
        system_instruction=(
            "You are a financial analysis assistant."
        ),
        temperature=0.1,
        json_output=True
    )

    print(json.dumps(
        result["parsed_content"],
        indent=4
    ))

    print("\nToken usage:")
    print(json.dumps(result["usage"], indent=4))

    print("\nGemini API test successful.")


if __name__ == "__main__":
    main()
