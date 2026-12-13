from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_recommend_outcome(self):
        self.before(3)
        result = run(self.path, 'recommend', {'quote': 'Q', 'gift': 'D'})
        for column, expected in {'ranking': ['F', 'G']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'offers', 'Q'))

    def test_offers_filter(self):
        self.before(4)
        items = query(self.path, 'offers', criteria={'quote': 'Q'})
        self.assertEqual(1, items['total'])
        self.assertEqual('Q', items['items'][0]['quote'])

    def test_recommend_idempotent_retry(self):
        self.before(3)
        body = {'quote': 'Q', 'gift': 'D'}
        result = run(self.path, 'recommend', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'recommend', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_recommend_stale_write(self):
        self.before(4)
        self.denied('recommend', {'quote': 'Q', 'gift': 'D'}, 'outdated', expected=0)

    def test_offers_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'offers', 'Q')
        versions = query(self.path, 'offers', 'Q', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_quote(self):
        self.before(3)
        body = {'quote': 'Q', 'gift': 'D'}
        del body['quote']
        self.denied('recommend', body, 'missing')

    def test_already_matched_after_5(self):
        self.before(5)
        self.denied('recommend', {'quote': 'Z', 'gift': 'D'}, 'already_matched')

    def test_quote_identity_after_4(self):
        self.before(4)
        self.denied('recommend', {'quote': 'Q', 'gift': 'D'}, 'quote_identity')
