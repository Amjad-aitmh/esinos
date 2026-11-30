"""
test_selftest.py - Run the esinos self-test with the standard unittest tool.

From the code/ folder:

    python3 -m unittest discover tests

Each check of selftest.py becomes one sub-test, so a wrong answer is
reported with its description, the value computed and the value expected.
"""

import os
import sys
import unittest

# selftest.py is in the parent folder (code/): make it importable from here.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import selftest


class SelfTest(unittest.TestCase):

    def test_known_answers(self):
        for description, computed, expected in selftest.checks():
            with self.subTest(description):
                self.assertEqual(computed, expected)


if __name__ == "__main__":
    unittest.main()
