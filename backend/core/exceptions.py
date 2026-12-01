"""Safe failure categories: inspect types and codes, never provider messages."""
import httpx
from pydantic import ValidationError
from google.genai.errors import APIError
from backend.core.config import ConfigurationError


class MalformedProviderResponse(ValueError):
    pass


class InvalidStructuredOutput(ValueError):
    pass


def error_category(error: Exception) -> str:
    if isinstance(error, ConfigurationError):
        return "missing_configuration"
    if isinstance(error, (ValidationError, InvalidStructuredOutput)):
        return "invalid_structured_output"
    if isinstance(error, MalformedProviderResponse):
        return "malformed_provider_response"
    if isinstance(error, (httpx.TimeoutException, TimeoutError)):
        return "timeout"
    if isinstance(error, httpx.TransportError):
        return "network_failure"
    code = None
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
    elif isinstance(error, APIError):
        code = error.code
    if code == 401:
        return "authentication_failure"
    if code == 403:
        return "authorization_failure"
    if code == 429:
        return "rate_limit"
    if isinstance(code, int) and 500 <= code <= 599:
        return "provider_server_error"
    if code is not None:
        return "provider_http_error"
    return "unexpected_internal_failure"
