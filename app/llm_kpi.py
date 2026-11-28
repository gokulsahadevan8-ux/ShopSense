import csv
import os
import threading
import time
from pathlib import Path
from time import perf_counter

import litellm


PROJECT_ROOT = Path(__file__).resolve().parents[1]
KPI_FILE = PROJECT_ROOT / "llm_kpis.csv"

# M7C5 settings
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))
LLM_RETRY_BACKOFF_SECONDS = float(
    os.getenv("LLM_RETRY_BACKOFF_SECONDS", "1")
)

LLM_FALLBACK_MODEL = os.getenv(
    "LLM_FALLBACK_MODEL",
    "gemini/gemini-flash-lite-latest",
)

BREAKER_FAILURE_THRESHOLD = int(
    os.getenv("LLM_BREAKER_FAILURE_THRESHOLD", "3")
)
BREAKER_RESET_SECONDS = float(
    os.getenv("LLM_BREAKER_RESET_SECONDS", "30")
)

# Manual fallback rates for Groq GPT-OSS 20B.
# USD per million tokens.
MANUAL_MODEL_RATES = {
    "gpt-oss-20b": {
        "input": 0.075,
        "output": 0.30,
    }
}

KPI_COLUMNS = [
    "operation",
    "latency_ms",
    "status",
    "error_type",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "cost_usd",
    "cost_status",
    "used_fallback",
    "fallback_model",
    "attempts",
    "circuit_breaker_state",
]


class CircuitOpenError(Exception):
    """Raised when the primary model circuit is open."""


# In-memory circuit breaker for the primary model.
_breaker_lock = threading.Lock()
_breaker_state = "closed"
_breaker_failures = 0
_breaker_opened_at = 0.0
_breaker_probe_in_progress = False


def _usage_value(usage, field: str) -> int:
    if usage is None:
        return 0

    if isinstance(usage, dict):
        return usage.get(field, 0) or 0

    return getattr(usage, field, 0) or 0


def _calculate_manual_cost(model: str, input_tokens: int, output_tokens: int):
    """
    Return (estimated_cost_usd, status) using a configured manual rate.
    Return ("", "unknown") if no manual rate is configured.
    """
    model_key = model.lower().split("/")[-1]
    rates = MANUAL_MODEL_RATES.get(model_key)

    if rates is None:
        return "", "unknown"

    cost_usd = (
        input_tokens * rates["input"]
        + output_tokens * rates["output"]
    ) / 1_000_000

    return cost_usd, "estimated_manual_rates"


def _is_transient_error(exc: Exception) -> bool:
    """
    Retry only likely transient errors: timeouts, connection failures,
    rate limits, and server-side errors. Do not retry ordinary client,
    authentication, or validation errors.
    """
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True

    status_code = (
        getattr(exc, "status_code", None)
        or getattr(getattr(exc, "response", None), "status_code", None)
    )

    if isinstance(status_code, int):
        return status_code in (408, 409, 429) or status_code >= 500

    error_name = type(exc).__name__.lower()
    transient_names = (
        "timeout",
        "connection",
        "ratelimit",
        "serviceunavailable",
        "internalservererror",
        "temporarilyunavailable",
    )

    return any(name in error_name for name in transient_names)


def _completion_with_retries(completion_kwargs: dict):
    """
    Make the initial request plus up to LLM_MAX_RETRIES retries.
    Retries use exponential backoff and happen only for transient errors.
    """
    attempts = 0

    while True:
        attempts += 1

        try:
            kwargs = dict(completion_kwargs)
            kwargs.setdefault("timeout", LLM_TIMEOUT_SECONDS)
            return litellm.completion(**kwargs), attempts

        except Exception as exc:
            retries_used = attempts - 1

            if not _is_transient_error(exc) or retries_used >= LLM_MAX_RETRIES:
                raise

            delay = LLM_RETRY_BACKOFF_SECONDS * (2 ** retries_used)
            time.sleep(delay)


def _breaker_allows_primary() -> bool:
    global _breaker_state, _breaker_opened_at, _breaker_probe_in_progress

    with _breaker_lock:
        if _breaker_state == "closed":
            return True

        if _breaker_state == "open":
            elapsed = perf_counter() - _breaker_opened_at

            if elapsed < BREAKER_RESET_SECONDS:
                return False

            _breaker_state = "half-open"
            _breaker_probe_in_progress = False

        # Only one request is allowed to probe while half-open.
        if _breaker_state == "half-open":
            if _breaker_probe_in_progress:
                return False

            _breaker_probe_in_progress = True
            return True

        return False


def _breaker_record_success():
    global _breaker_state, _breaker_failures, _breaker_probe_in_progress

    with _breaker_lock:
        _breaker_state = "closed"
        _breaker_failures = 0
        _breaker_probe_in_progress = False


def _breaker_record_failure():
    global _breaker_state, _breaker_failures
    global _breaker_opened_at, _breaker_probe_in_progress

    with _breaker_lock:
        if _breaker_state == "half-open":
            # A failed probe immediately reopens the breaker.
            _breaker_state = "open"
            _breaker_opened_at = perf_counter()
            _breaker_probe_in_progress = False
            _breaker_failures = BREAKER_FAILURE_THRESHOLD
            return

        _breaker_failures += 1

        if _breaker_failures >= BREAKER_FAILURE_THRESHOLD:
            _breaker_state = "open"
            _breaker_opened_at = perf_counter()

        _breaker_probe_in_progress = False


def _breaker_current_state() -> str:
    with _breaker_lock:
        return _breaker_state


def _get_response_cost(response, model: str, operation: str):
    usage = getattr(response, "usage", None)
    input_tokens = _usage_value(usage, "prompt_tokens")
    output_tokens = _usage_value(usage, "completion_tokens")

    try:
        cost_usd = litellm.completion_cost(completion_response=response)
        return (
            input_tokens,
            output_tokens,
            cost_usd,
            "calculated",
        )

    except Exception as exc:
        cost_usd, cost_status = _calculate_manual_cost(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

        if cost_status == "estimated_manual_rates":
            print(
                f"[KPI cost fallback] operation={operation}, "
                f"model={model}, "
                f"reason={type(exc).__name__}: {exc}"
            )
        else:
            print(
                f"[KPI cost error] operation={operation}, "
                f"model={model}, "
                f"error={type(exc).__name__}: {exc}"
            )

        return input_tokens, output_tokens, cost_usd, cost_status


def call_llm_with_kpi(operation: str, **completion_kwargs):
    started_at = perf_counter()

    primary_model = completion_kwargs.get("model", "")
    used_fallback = False
    fallback_model = ""
    total_attempts = 0
    last_error = None

    try:
        if _breaker_allows_primary():
            try:
                response, attempts = _completion_with_retries(completion_kwargs)
                total_attempts += attempts
                _breaker_record_success()

            except Exception as exc:
                total_attempts += min(LLM_MAX_RETRIES + 1, 1)
                last_error = exc
                _breaker_record_failure()

                # Retry count is tracked by _completion_with_retries.
                # If primary failed, try the configured fallback model.
                used_fallback = True
                fallback_model = LLM_FALLBACK_MODEL

                fallback_kwargs = dict(completion_kwargs)
                fallback_kwargs["model"] = fallback_model

                # Use the standard Gemini key if configured.
                gemini_api_key = os.getenv("GEMINI_API_KEY")
                if gemini_api_key:
                    fallback_kwargs["api_key"] = gemini_api_key

                response, fallback_attempts = _completion_with_retries(
                    fallback_kwargs
                )
                total_attempts += fallback_attempts

        else:
            # Primary circuit is open; route directly to the fallback.
            used_fallback = True
            fallback_model = LLM_FALLBACK_MODEL

            fallback_kwargs = dict(completion_kwargs)
            fallback_kwargs["model"] = fallback_model

            gemini_api_key = os.getenv("GEMINI_API_KEY")
            if gemini_api_key:
                fallback_kwargs["api_key"] = gemini_api_key

            response, fallback_attempts = _completion_with_retries(
                fallback_kwargs
            )
            total_attempts += fallback_attempts

        model_for_cost = fallback_model if used_fallback else primary_model
        (
            input_tokens,
            output_tokens,
            cost_usd,
            cost_status,
        ) = _get_response_cost(response, model_for_cost, operation)

        latency_ms = round((perf_counter() - started_at) * 1000, 2)

        _write_row({
            "operation": operation,
            "latency_ms": latency_ms,
            "status": "success",
            "error_type": "",
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "cost_usd": cost_usd,
            "cost_status": cost_status,
            "used_fallback": used_fallback,
            "fallback_model": fallback_model,
            "attempts": total_attempts,
            "circuit_breaker_state": _breaker_current_state(),
        })

        return response

    except Exception as exc:
        latency_ms = round((perf_counter() - started_at) * 1000, 2)

        _write_row({
            "operation": operation,
            "latency_ms": latency_ms,
            "status": "failure",
            "error_type": type(exc).__name__,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "cost_usd": "",
            "cost_status": "unknown",
            "used_fallback": used_fallback,
            "fallback_model": fallback_model,
            "attempts": total_attempts,
            "circuit_breaker_state": _breaker_current_state(),
        })

        raise


def _write_row(row: dict):
    """
    Append a KPI row. If the CSV already exists with an older header,
    expand the header and preserve existing rows.
    """
    file_exists = KPI_FILE.exists() and KPI_FILE.stat().st_size > 0

    if file_exists:
        with KPI_FILE.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            existing_columns = reader.fieldnames or []
            existing_rows = list(reader)

        if any(column not in existing_columns for column in KPI_COLUMNS):
            merged_columns = existing_columns + [
                column for column in KPI_COLUMNS
                if column not in existing_columns
            ]

            temp_file = KPI_FILE.with_suffix(".tmp")

            with temp_file.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=merged_columns)
                writer.writeheader()
                writer.writerows(existing_rows)

            os.replace(temp_file, KPI_FILE)

    with KPI_FILE.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=KPI_COLUMNS)

        if not file_exists:
            writer.writeheader()

        writer.writerow(row)