from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_freeze_outcome(self):
        self.before(4)
        result = run(self.path, 'freeze', {'hold_id': 'H', 'quote': 'Q', 'fund': 'F'})
        for column, expected in {'amount': 800}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'freezes', 'H'))

    def test_freezes_filter(self):
        self.before(5)
        items = query(self.path, 'freezes', criteria={'hold_id': 'H'})
        self.assertEqual(1, items['total'])
        self.assertEqual('H', items['items'][0]['hold_id'])

    def test_freeze_idempotent_retry(self):
        self.before(4)
        body = {'hold_id': 'H', 'quote': 'Q', 'fund': 'F'}
        result = run(self.path, 'freeze', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'freeze', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_freeze_stale_write(self):
        self.before(5)
        self.denied('freeze', {'hold_id': 'H', 'quote': 'Q', 'fund': 'F'}, 'outdated', expected=0)

    def test_freezes_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'freezes', 'H')
        versions = query(self.path, 'freezes', 'H', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_hold_id(self):
        self.before(4)
        body = {'hold_id': 'H', 'quote': 'Q', 'fund': 'F'}
        del body['hold_id']
        self.denied('freeze', body, 'missing')

    def test_gift_locked_after_5(self):
        self.before(5)
        self.denied('freeze', {'hold_id': 'H3', 'quote': 'Q', 'fund': 'G'}, 'gift_locked')

    def test_refresh_funds_after_8(self):
        self.before(8)
        self.denied('freeze', {'hold_id': 'H2', 'quote': 'Q', 'fund': 'F'}, 'refresh_funds')
