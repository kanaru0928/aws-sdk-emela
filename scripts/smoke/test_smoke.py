import os
import unittest
from unittest.mock import patch

with patch.dict(os.environ, AWS_MODELS='.', EMULATOR_DIR='.'):
    from run import classify, compare


def result(expect, actual, statuses, unsupported=()):
    row = dict(service='service', operation='operation', id='case',
               expect=expect, unsupported_params=unsupported)
    classify(row, actual, statuses)
    return row


class Verdicts(unittest.TestCase):
    def test_failure_requires_client_error_response(self):
        for outcome, http, status in [
            ('error:unknown', [404], 'passed'),
            ('error:NotImplemented', [501], 'failed'),
            ('decode', [400], 'failed'),
            ('transport', [], 'error'),
            ('error:unknown', [400, 400], 'error'),
        ]:
            with self.subTest(outcome=outcome, http=http):
                row = result({'failure': {}}, outcome, http)
                self.assertEqual(row['status'], status)

    def test_specific_error(self):
        expected = {'failure': {'errorId': 'example#DBNotFound'}}
        self.assertEqual(result(expected, 'error:DbNotFound', [404])['status'], 'passed')
        self.assertEqual(result(expected, 'error:unknown', [404])['status'], 'failed')

    def test_ignored_parameters_are_never_counted_as_passing(self):
        row = result({'success': {}}, 'success', [200], ['uri'])
        self.assertEqual(row['status'], 'unsupported')

    def test_baseline_only_accepts_known_differences_and_improvements(self):
        passed = result({'success': {}}, 'success', [200])
        failed = result({'success': {}}, 'error:NotFound', [404])
        error = result({'success': {}}, 'transport', [])
        self.assertFalse(compare([failed], [passed]))
        self.assertFalse(compare([failed], [failed]))
        self.assertTrue(compare([passed], [failed]))
        self.assertTrue(compare([failed], [dict(failed, http=[400])]))
        self.assertTrue(compare([error], [error]))
        with self.assertRaises(ValueError):
            compare([passed], [])


if __name__ == '__main__':
    unittest.main()
