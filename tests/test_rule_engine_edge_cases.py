from app.services.rule_engine import RuleEngine


def test_missing_conditional_evidence_is_not_a_pass():
    rule = {"if": {"field": "days", "operator": "greater_than", "expected": 90},
            "then": {"field": "active", "operator": "equals", "expected": False}}
    assert RuleEngine().evaluate(rule, {})["status"] == "UNKNOWN"
    assert RuleEngine().evaluate(rule, {"days": 30})["status"] == "PASS"


def test_invalid_and_incompatible_rules_are_unknown():
    engine = RuleEngine()
    assert engine.evaluate({"field": "x", "operator": "bogus", "expected": 1}, {"x": 2})["status"] == "UNKNOWN"
    assert engine.evaluate({"field": "x", "operator": "greater_than", "expected": 1}, {"x": "two"})["status"] == "UNKNOWN"
    assert engine.evaluate({"field": "x", "operator": "equals", "expected": True}, {"x": 1})["status"] == "UNKNOWN"
    assert engine.evaluate({"all_of": []}, {})["status"] == "UNKNOWN"


def test_composite_preserves_unknown_unless_a_rule_fails():
    engine = RuleEngine()
    rule = {"all_of": [{"field": "a", "operator": "equals", "expected": True},
                       {"field": "b", "operator": "equals", "expected": True}]}
    assert engine.evaluate(rule, {"a": True})["status"] == "UNKNOWN"
    assert engine.evaluate(rule, {"a": False})["status"] == "FAIL"
