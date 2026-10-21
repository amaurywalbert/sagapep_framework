"""Progress stays bounded on fast jobs, reflects completed work and survives cancellation."""
import unittest
from unittest.mock import patch

from sagapep.external_progress import ValidationProgress


class ValidationProgressTests(unittest.TestCase):
    def test_fast_large_batch_preserves_order_and_emits_only_completion(self):
        messages = []
        with patch('sagapep.external_progress.monotonic', return_value=0):
            progress = ValidationProgress(messages.append, 6)
            values = list(progress.iterate(range(10000), 'Itens'))
        self.assertEqual(values, list(range(10000)))
        self.assertEqual(len(messages), 1)
        self.assertIn('10000/10000 (100%)', messages[0])

    def test_slow_batch_reports_completed_counts_periodically_and_at_end(self):
        messages, completed = [], []
        clock = [0]
        with patch('sagapep.external_progress.monotonic', side_effect=lambda: clock[0]):
            progress = ValidationProgress(messages.append, 6)
            progress.stage(2, 'Carregando modelos...')
            for item in progress.iterate(range(50), 'Modelos carregados'):
                completed.append(item)
                clock[0] += 1
        self.assertEqual(len(completed), 50)
        self.assertEqual(len(messages), 5)
        self.assertIn('[2/6]', messages[0])
        for message, count in zip(messages[1:], (15, 30, 45, 50)):
            self.assertIn(f'{count}/50', message)
        self.assertIn('00:50', messages[-1])

    def test_interrupted_batch_never_reports_incomplete_item_as_completed(self):
        messages = []
        with patch('sagapep.external_progress.monotonic', return_value=0):
            progress = ValidationProgress(messages.append, 6)
            with self.assertRaises(KeyboardInterrupt):
                for _ in progress.iterate(range(50), 'Modelos carregados'):
                    raise KeyboardInterrupt
        self.assertEqual(messages, [])


if __name__ == '__main__':
    unittest.main()
