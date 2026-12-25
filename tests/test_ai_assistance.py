from types import SimpleNamespace

from app.services.ai_assistance import AIAssistanceService, redact


class Provider:
    def __init__(self, response):
        self.response = response
        self.prompt = None

    def generate_remediation(self, prompt):
        self.prompt = prompt
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_redaction_nested():
    assert redact({"api_key": "abc", "nested": [{"password": "xyz"}]}) == {
        "api_key": "[redacted]", "nested": [{"password": "[redacted]"}]}


def test_valid_model_response_is_validated_and_redacted():
    provider = Provider('{"explanation":"Review configuration", "root_cause":"Needs review", "recommended_steps":["Rotate token=abc"]}')
    result = AIAssistanceService(provider).remediation(
        control=SimpleNamespace(name="MFA", description="password=hidden"),
        finding=SimpleNamespace(description="Check configuration"))
    assert result.source == "ai"
    assert "hidden" not in provider.prompt
    assert "abc" not in result.advice.recommended_steps[0]


def test_invalid_or_unavailable_model_returns_labelled_fallback():
    for response in ('{"explanation":"missing fields"}', TimeoutError()):
        result = AIAssistanceService(Provider(response)).remediation(
            control=SimpleNamespace(name="MFA", description="MFA required"),
            finding=SimpleNamespace(description="MFA disabled"))
        assert result.source == "deterministic_fallback"
        assert result.advice.recommended_steps
