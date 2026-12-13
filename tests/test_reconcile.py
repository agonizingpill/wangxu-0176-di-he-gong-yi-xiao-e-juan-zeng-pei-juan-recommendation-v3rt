from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_reconcile_outcome(self):
        self.before(7)
        result = run(self.path, 'reconcile', {'receipt': 'R', 'hold_id': 'H', 'received': 0})
        for column, expected in {'outcome': 'released'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'receipts', 'R'))

    def test_receipts_filter(self):
        self.before(8)
        items = query(self.path, 'receipts', criteria={'receipt': 'R'})
        self.assertEqual(1, items['total'])
        self.assertEqual('R', items['items'][0]['receipt'])

    def test_reconcile_idempotent_retry(self):
        self.before(7)
        body = {'receipt': 'R', 'hold_id': 'H', 'received': 0}
        result = run(self.path, 'reconcile', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'reconcile', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_reconcile_stale_write(self):
        self.before(8)
        self.denied('reconcile', {'receipt': 'R', 'hold_id': 'H', 'received': 0}, 'outdated', expected=0)

    def test_receipts_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'receipts', 'R')
        versions = query(self.path, 'receipts', 'R', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_receipt(self):
        self.before(7)
        body = {'receipt': 'R', 'hold_id': 'H', 'received': 0}
        del body['receipt']
        self.denied('reconcile', body, 'missing')

    def test_not_pending_after_8(self):
        self.before(8)
        self.denied('reconcile', {'receipt': 'X', 'hold_id': 'H', 'received': 600}, 'not_pending')

    def test_amount_mismatch_after_6(self):
        self.before(6)
        self.denied('reconcile', {'receipt': 'R', 'hold_id': 'H', 'received': 500}, 'amount_mismatch')
