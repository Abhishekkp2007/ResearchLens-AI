import unittest
from unittest.mock import Mock, patch

import httpx
from google.genai.errors import APIError
from google.genai._gaos.lib.compat_errors import (
    APIError as CompatAPIError,
    APITimeoutError,
)

from components.gemini_analysis import (
    DEFAULT_MODEL,
    DEFAULT_FALLBACK_MODEL,
    GEMINI_REQUEST_TIMEOUT_MS,
    GEMINI_TIMEOUT_MESSAGE,
    GeminiAnalysisError,
    analyze_abstract,
    resolve_api_key,
    resolve_gemini_models,
)


ABSTRACT = (
    "We conducted a randomized controlled trial in 120 adults. "
    "The intervention improved adherence at 12 weeks. "
    "Follow-up was limited to a single center."
)
PAPER = {
    "title": "Retrieved study",
    "authors": "A. Author",
    "year": 2024,
    "journal": "Research Journal",
    "doi": "10.1234/real-study",
    "pmid": "123456",
    "abstract": ABSTRACT,
    "url": "https://doi.org/10.1234/real-study",
}


def valid_model_response():
    return {
        "abstract_summary": "The trial reported improved adherence over 12 weeks.",
        "summary_quotes": ["The intervention improved adherence at 12 weeks."],
        "evidence_interpretation": (
            "The abstract describes an adherence outcome over a 12-week follow-up."
        ),
        "interpretation_quotes": ["improved adherence at 12 weeks"],
        "methodology": "Randomized controlled trial",
        "methodology_quote": "We conducted a randomized controlled trial in 120 adults.",
        "sample_size": "120 adults",
        "sample_size_quote": "in 120 adults.",
        "key_findings": [
            {
                "statement": "Adherence improved at 12 weeks.",
                "quote": "The intervention improved adherence at 12 weeks.",
            },
            {
                "statement": "A fabricated mortality result.",
                "quote": "Mortality decreased by 90%.",
            },
        ],
        "limitations": [
            {
                "statement": "Follow-up was limited to a single center.",
                "quote": "Follow-up was limited to a single center.",
            },
        ],
        "question_answer": "The abstract describes a randomized controlled trial.",
        "answer_quotes": ["randomized controlled trial"],
    }


def sdk_api_error(status_code):
    request = httpx.Request("POST", "https://generativelanguage.googleapis.com")
    response = httpx.Response(status_code, request=request)
    return CompatAPIError.generate(
        status_code,
        {"message": "simulated API response"},
        f"simulated HTTP {status_code}",
        response,
    )


class GeminiConfigurationTests(unittest.TestCase):
    def test_api_key_prefers_environment_then_streamlit_secret(self):
        self.assertEqual(
            resolve_api_key(
                environment={"GEMINI_API_KEY": " env-key "},
                secrets={"GEMINI_API_KEY": "secret-key"},
            ),
            "env-key",
        )
        self.assertEqual(
            resolve_api_key(
                environment={},
                secrets={"GEMINI_API_KEY": " secret-key "},
            ),
            "secret-key",
        )
        self.assertIsNone(resolve_api_key(environment={}, secrets={}))

    def test_model_settings_prefer_environment_then_secrets(self):
        self.assertEqual(
            resolve_gemini_models(
                environment={"GEMINI_MODEL": "env-primary"},
                secrets={
                    "GEMINI_MODEL": "secret-primary",
                    "GEMINI_FALLBACK_MODEL": "secret-fallback",
                },
            ),
            ("env-primary", "secret-fallback"),
        )
        self.assertEqual(
            resolve_gemini_models(environment={}, secrets={}),
            (DEFAULT_MODEL, DEFAULT_FALLBACK_MODEL),
        )
        self.assertEqual(
            resolve_gemini_models(
                environment={"GEMINI_FALLBACK_MODEL": ""},
                secrets={},
            ),
            (DEFAULT_MODEL, None),
        )


class GeminiEvidenceTests(unittest.TestCase):
    @patch("components.gemini_analysis._request_gemini_json")
    def test_extracts_only_quote_supported_fields_and_metadata_citation(self, request):
        request.return_value = valid_model_response()

        result = analyze_abstract(PAPER, "test-key", question="What was the design?")

        self.assertEqual(result["abstract_summary"], valid_model_response()["abstract_summary"])
        self.assertEqual(
            result["evidence_interpretation"],
            valid_model_response()["evidence_interpretation"],
        )
        self.assertEqual(
            result["interpretation_quotes"],
            valid_model_response()["interpretation_quotes"],
        )
        self.assertEqual(result["methodology"]["text"], "Randomized controlled trial")
        self.assertEqual(result["sample_size"]["text"], "120 adults")
        self.assertEqual(len(result["key_findings"]), 1)
        self.assertEqual(len(result["limitations"]), 1)
        self.assertEqual(
            result["citation"],
            {
                "title": "Retrieved study",
                "authors": "A. Author",
                "year": 2024,
                "journal": "Research Journal",
                "doi": "10.1234/real-study",
                "pmid": "123456",
                "url": "https://doi.org/10.1234/real-study",
            },
        )
        self.assertEqual(
            result["source_scope"],
            "Retrieved abstract only; no full-text analysis was performed.",
        )
        self.assertEqual(result["rejected_unsupported_items"], 1)
        self.assertEqual(result["question_answer"], "The abstract describes a randomized controlled trial.")
        request.assert_called_once()

    @patch("components.gemini_analysis.get_streamlit_gemini_models")
    @patch("components.gemini_analysis._request_gemini_json")
    def test_analysis_uses_configured_primary_and_fallback_models(
        self, request, model_configuration
    ):
        model_configuration.return_value = ("configured-primary", "configured-fallback")
        request.return_value = valid_model_response()

        analyze_abstract(PAPER, "test-key")

        self.assertEqual(request.call_args.args[1], "configured-primary")
        self.assertEqual(request.call_args.kwargs["fallback_model"], "configured-fallback")

    @patch("components.gemini_analysis._request_gemini_json")
    def test_rejects_summary_without_exact_supporting_excerpt(self, request):
        response = valid_model_response()
        response["summary_quotes"] = ["A quote not present in the abstract."]
        request.return_value = response

        with self.assertRaisesRegex(GeminiAnalysisError, "matching abstract excerpt"):
            analyze_abstract(PAPER, "test-key")

    @patch("components.gemini_analysis._request_gemini_json")
    def test_does_not_show_question_answer_without_matching_quote(self, request):
        response = valid_model_response()
        response["answer_quotes"] = ["This is not in the abstract."]
        request.return_value = response

        result = analyze_abstract(PAPER, "test-key", question="Any question?")

        self.assertIsNone(result["question_answer"])
        self.assertEqual(result["answer_quotes"], [])

    @patch("components.gemini_analysis._request_gemini_json")
    def test_does_not_show_interpretation_without_matching_quote(self, request):
        response = valid_model_response()
        response["interpretation_quotes"] = ["No matching source text."]
        request.return_value = response

        result = analyze_abstract(PAPER, "test-key")

        self.assertIsNone(result["evidence_interpretation"])
        self.assertEqual(result["interpretation_quotes"], [])

    def test_requires_an_abstract_and_a_key_before_calling_model(self):
        with self.assertRaisesRegex(GeminiAnalysisError, "API key is missing"):
            analyze_abstract(PAPER, "")
        with self.assertRaisesRegex(GeminiAnalysisError, "no abstract"):
            analyze_abstract({**PAPER, "abstract": None}, "test-key")


class GeminiSdkTests(unittest.TestCase):
    @patch("google.genai.Client")
    def test_uses_official_interactions_api_structured_output_and_no_server_storage(self, client_class):
        interaction = Mock(output_text='{"structured": true}')
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.return_value = interaction

        from components.gemini_analysis import _request_gemini_json

        result = _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(result, {"structured": True})
        client_class.assert_called_once()
        request = client.interactions.create.call_args.kwargs
        self.assertEqual(request["model"], DEFAULT_MODEL)
        self.assertEqual(request["input"], "prompt")
        self.assertEqual(request["response_format"]["mime_type"], "application/json")
        self.assertFalse(request["store"])
        http_options = client_class.call_args.kwargs["http_options"]
        self.assertEqual(http_options.timeout, GEMINI_REQUEST_TIMEOUT_MS)
        self.assertEqual(http_options.retry_options.attempts, 1)

    @patch("google.genai.Client")
    def test_api_timeout_returns_friendly_message_without_retry(self, client_class):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = APITimeoutError(
            httpx.Request("POST", "https://generativelanguage.googleapis.com")
        )

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaises(GeminiAnalysisError) as raised:
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(str(raised.exception), GEMINI_TIMEOUT_MESSAGE)
        self.assertEqual(client.interactions.create.call_count, 1)

    @patch("google.genai.Client")
    def test_read_timeout_returns_friendly_message_without_duplicate_request(self, client_class):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = httpx.ReadTimeout("response timed out")

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaises(GeminiAnalysisError) as raised:
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(str(raised.exception), GEMINI_TIMEOUT_MESSAGE)
        self.assertEqual(client.interactions.create.call_count, 1)

    @patch("components.gemini_analysis.random.uniform", return_value=0)
    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_retries_a_connect_timeout_once(self, client_class, sleep, _jitter):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = [
            httpx.ConnectTimeout("connection timed out"),
            Mock(output_text='{"structured": true}'),
        ]

        from components.gemini_analysis import _request_gemini_json

        self.assertEqual(
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt"),
            {"structured": True},
        )
        self.assertEqual(client.interactions.create.call_count, 2)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.5])

    @patch("components.gemini_analysis.random.uniform", return_value=0)
    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_retries_a_connection_error_once(self, client_class, sleep, _jitter):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = [
            httpx.ConnectError("connection refused"),
            httpx.ConnectError("connection refused"),
            Mock(output_text='{"structured": true}'),
        ]

        from components.gemini_analysis import _request_gemini_json

        self.assertEqual(
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt"),
            {"structured": True},
        )
        self.assertEqual(client.interactions.create.call_count, 3)
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [0.5, 1.0],
        )

    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_converts_api_rate_limit_without_retrying(self, client_class, sleep):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = APIError(429, {"message": "rate limited"})

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaisesRegex(GeminiAnalysisError, "rate-limiting"):
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(client.interactions.create.call_count, 1)
        client.models.get.assert_not_called()
        sleep.assert_not_called()

    @patch("components.gemini_analysis.random.uniform", return_value=0)
    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_retries_primary_503_with_exponential_backoff_then_uses_verified_fallback(
        self, client_class, sleep, _jitter
    ):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = [
            sdk_api_error(503),
            sdk_api_error(503),
            sdk_api_error(503),
            Mock(output_text='{"structured": true}'),
        ]

        from components.gemini_analysis import _request_gemini_json

        result = _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(result, {"structured": True})
        self.assertEqual(client.interactions.create.call_count, 4)
        models_used = [
            call.kwargs["model"]
            for call in client.interactions.create.call_args_list
        ]
        self.assertEqual(
            models_used,
            [DEFAULT_MODEL, DEFAULT_MODEL, DEFAULT_MODEL, DEFAULT_FALLBACK_MODEL],
        )
        client.models.get.assert_called_once_with(model=DEFAULT_FALLBACK_MODEL)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1.0, 2.0])

    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_does_not_retry_unsupported_primary_model(self, client_class, sleep):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = sdk_api_error(404)

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaisesRegex(GeminiAnalysisError, "unavailable or unsupported"):
            _request_gemini_json("test-key", "unknown-model", "prompt")

        self.assertEqual(client.interactions.create.call_count, 1)
        client.models.get.assert_not_called()
        sleep.assert_not_called()

    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_does_not_retry_invalid_api_key(self, client_class, sleep):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = sdk_api_error(401)

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaisesRegex(GeminiAnalysisError, "rejected the API key"):
            _request_gemini_json("invalid-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(client.interactions.create.call_count, 1)
        client.models.get.assert_not_called()
        sleep.assert_not_called()

    @patch("components.gemini_analysis.random.uniform", return_value=0)
    @patch("components.gemini_analysis.time.sleep")
    @patch("google.genai.Client")
    def test_fallback_is_not_used_when_model_lookup_fails(
        self, client_class, sleep, _jitter
    ):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = [
            sdk_api_error(503),
            sdk_api_error(503),
            sdk_api_error(503),
        ]
        client.models.get.side_effect = sdk_api_error(404)

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaisesRegex(GeminiAnalysisError, "fallback model .* unavailable"):
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(client.interactions.create.call_count, 3)
        client.models.get.assert_called_once_with(model=DEFAULT_FALLBACK_MODEL)
        self.assertEqual(sleep.call_count, 2)

    @patch("components.gemini_analysis.time.sleep")
    @patch("components.gemini_analysis.random.uniform", return_value=0)
    @patch("google.genai.Client")
    def test_maps_network_error_after_one_safe_retry(self, client_class, _jitter, sleep):
        client = client_class.return_value.__enter__.return_value
        client.interactions.create.side_effect = [
            httpx.ConnectError("network unavailable"),
            httpx.ConnectError("network unavailable"),
            httpx.ConnectError("network unavailable"),
        ]

        from components.gemini_analysis import _request_gemini_json

        with self.assertRaisesRegex(GeminiAnalysisError, "could not be reached"):
            _request_gemini_json("test-key", DEFAULT_MODEL, "prompt")

        self.assertEqual(client.interactions.create.call_count, 3)
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [0.5, 1.0],
        )
        client.models.get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
