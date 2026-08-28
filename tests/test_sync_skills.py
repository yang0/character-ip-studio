import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.sync_skills import (
    NODE_SKILL_NAMES,
    ROOT_SKILL_NAME,
    SKILL_NAMES,
    compute_tree_hash,
    sync_skill,
)


class TestSyncSkills(unittest.TestCase):
    def test_names(self):
        self.assertEqual(ROOT_SKILL_NAME, "character-ip-studio")
        self.assertEqual(len(NODE_SKILL_NAMES), 5)
        self.assertIn("character-intake", NODE_SKILL_NAMES)
        self.assertIn("character-design-director", NODE_SKILL_NAMES)

    def test_compute_tree_hash(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir)
            (p / "SKILL.md").write_text("# Test\n", encoding="utf-8")
            h1 = compute_tree_hash(p)
            self.assertTrue(len(h1) == 64)

            # Test sync
            dst = Path(tmpdir) / "dst"
            h2 = sync_skill(p, dst)
            self.assertEqual(h1, h2)


if __name__ == "__main__":
    unittest.main()
