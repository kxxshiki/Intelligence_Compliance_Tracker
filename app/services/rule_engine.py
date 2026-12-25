from __future__ import annotations

from datetime import datetime
from typing import Any


class RuleEngine:
    def _get_value(self, data: dict, field: str) -> Any:
        return data.get(field)

    def _matches_operator(self, actual: Any, operator: str, expected: Any) -> bool:
        if operator == "equals":
            return actual == expected
        if operator == "not_equals":
            return actual != expected
        if operator == "greater_than":
            return actual is not None and expected is not None and actual > expected
        if operator == "less_than":
            return actual is not None and expected is not None and actual < expected
        if operator == "exists":
            return actual is not None
        if operator == "contains":
            return actual is not None and expected in str(actual)
        return False

    def _evaluate_rule(self, rule: dict, facts: dict) -> tuple[str, str]:
        if not isinstance(rule, dict):
            return "UNKNOWN", "Rule is not structured correctly."
        field = rule.get("field")
        operator = rule.get("operator")
        expected = rule.get("expected")
        if not isinstance(field, str) or operator not in {"equals", "not_equals", "greater_than", "less_than", "exists", "contains"}:
            return "UNKNOWN", "Rule is not structured correctly."
        actual = self._get_value(facts, field)
        if operator == "exists":
            return ("PASS", "Field exists.") if actual is not None else ("FAIL", f"Field '{field}' is missing.")
        if actual is None or "expected" not in rule:
            return "UNKNOWN", f"Field '{field}' or expected value is unavailable."
        if operator in {"equals", "not_equals"} and isinstance(actual, bool) != isinstance(expected, bool):
            return "UNKNOWN", f"Field '{field}' has an incompatible value."
        try:
            matches = self._matches_operator(actual, operator, expected)
        except (TypeError, ValueError):
            return "UNKNOWN", f"Field '{field}' has an incompatible value."
        if matches:
            return "PASS", f"Condition '{field} {operator} {expected}' passed."
        return "FAIL", f"Condition '{field} {operator} {expected}' failed (actual: {actual})."

    def evaluate(self, rule_definition: dict, facts: dict) -> dict:
        if not isinstance(rule_definition, dict):
            return {"status": "UNKNOWN", "reason": "No rule definition available."}
        if "if" in rule_definition and "then" in rule_definition:
            condition = rule_definition["if"]
            then_rule = rule_definition["then"]
            condition_status, _ = self._evaluate_rule(condition, facts)
            if condition_status == "UNKNOWN":
                return {"status": "UNKNOWN", "reason": "Conditional rule could not be evaluated with the available evidence.", "evaluated_at": datetime.utcnow().isoformat()}
            if condition_status != "PASS":
                return {
                    "status": "PASS",
                    "reason": "Conditional rule did not apply because required condition was not met.",
                    "evaluated_at": datetime.utcnow().isoformat(),
                }
            then_status, then_reason = self._evaluate_rule(then_rule, facts)
            return {"status": then_status, "reason": then_reason, "evaluated_at": datetime.utcnow().isoformat()}
        if "field" in rule_definition:
            status, reason = self._evaluate_rule(rule_definition, facts)
            return {"status": status, "reason": reason, "evaluated_at": datetime.utcnow().isoformat()}
        if "all_of" in rule_definition:
            if not isinstance(rule_definition["all_of"], list) or not rule_definition["all_of"]:
                return {"status": "UNKNOWN", "reason": "Composite rule must contain sub-rules."}
            results = [self.evaluate(item, facts) for item in rule_definition["all_of"]]
            if all(item["status"] == "PASS" for item in results):
                return {"status": "PASS", "reason": "All sub-rules passed.", "evaluated_at": datetime.utcnow().isoformat()}
            failed_reason = "; ".join(item["reason"] for item in results if item["status"] != "PASS")
            status = "FAIL" if any(item["status"] == "FAIL" for item in results) else "UNKNOWN"
            return {"status": status, "reason": failed_reason, "evaluated_at": datetime.utcnow().isoformat()}
        return {"status": "UNKNOWN", "reason": "Unsupported rule structure.", "evaluated_at": datetime.utcnow().isoformat()}
