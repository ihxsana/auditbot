import unittest

from auditbot.experiments.comparative.runners import CORE_LLM_PROMPT, run_hybrid, run_llm_only, run_rule_only


class RunnerIsolationTests(unittest.TestCase):
    def setUp(self):
        self.ddl = "CREATE TABLE event_log (event_name TEXT NOT NULL);"

    def test_rule_only_uses_reference_catalog(self):
        issues = run_rule_only(self.ddl)

        self.assertEqual(["missing_primary_key"], [issue["type"] for issue in issues])
        self.assertEqual(["R-B01"], [issue["rule_id"] for issue in issues])

    def test_llm_only_uses_injected_llm_and_does_not_add_rules(self):
        def fake_llm(system_prompt, user_prompt):
            self.assertIn("missing_primary_key", system_prompt)
            self.assertIn("event_log", user_prompt)
            return '{"issues": []}'

        self.assertEqual([], run_llm_only(self.ddl, llm_call=fake_llm))

    def test_hybrid_merges_llm_and_reference_rule_outputs_by_exact_signature(self):
        def fake_llm(system_prompt, user_prompt):
            return (
                '{"issues": ['
                '{"type":"missing_primary_key","table":"event_log","column":null,"severity":"high"},'
                '{"type":"invalid_foreign_key_target","table":"event_log","column":"owner_id","severity":"high"}'
                ']}'
            )

        issues = run_hybrid(self.ddl, llm_call=fake_llm)

        self.assertEqual(2, len(issues))
        self.assertEqual(
            {"missing_primary_key", "invalid_foreign_key_target"},
            {issue["type"] for issue in issues},
        )

    def test_llm_output_outside_core_scope_is_retained_for_scoring_not_silently_dropped(self):
        def fake_llm(system_prompt, user_prompt):
            return '{"issues": [{"type":"dirty_data","table":"event_log","column":"event_name","severity":"high"}]}'

        issues = run_llm_only(self.ddl, llm_call=fake_llm)

        self.assertEqual("dirty_data", issues[0]["type"])
        self.assertEqual("llm", issues[0]["origin"])