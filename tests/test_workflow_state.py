import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.workflow_state import (
    build_default_output_contract,
    build_revision_output_contract,
    validate_output_contract,
)


class TestWorkflowState(unittest.TestCase):
    def test_default_output_contract(self):
        contract = build_default_output_contract()
        self.assertEqual(len(contract), 3)
        self.assertEqual([c["label"] for c in contract], ["A", "B", "C"])
        for c in contract:
            self.assertEqual(c["type"], "ip_candidate")
            self.assertEqual(c["aspect_ratio"], "direction_selected")
            self.assertTrue(c["complete_full_body"])

        errors = validate_output_contract(contract)
        self.assertEqual(errors, [])

    def test_revision_output_contract(self):
        for label in ("A", "B", "C"):
            contract = build_revision_output_contract(label)
            self.assertEqual(len(contract), 1)
            self.assertEqual(contract[0]["label"], label)
            self.assertEqual(contract[0]["type"], "ip_candidate_revision")
            errors = validate_output_contract(contract, revision=True)
            self.assertEqual(errors, [])

    def test_forbidden_types(self):
        forbidden_samples = [
            {"label": "A", "type": "turnaround", "count": 1, "aspect_ratio": "1:1", "complete_full_body": True},
            {"label": "B", "type": "three_view", "count": 1, "aspect_ratio": "1:1", "complete_full_body": True},
            {"label": "C", "type": "expression_grid", "count": 1, "aspect_ratio": "1:1", "complete_full_body": True},
        ]
        errors = validate_output_contract(forbidden_samples)
        self.assertTrue(len(errors) > 0)


if __name__ == "__main__":
    unittest.main()
