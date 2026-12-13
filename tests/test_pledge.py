from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_pledge_outcome(self):
        self.before(2)
        result = run(self.path, 'pledge', {'gift': 'D', 'donor': '林', 'topics': ['助老', '教育'], 'cents': 600})
        for column, expected in {'cents': 600}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'pledges', 'D'))

    def test_pledges_filter(self):
        self.before(3)
        items = query(self.path, 'pledges', criteria={'gift': 'D'})
        self.assertEqual(1, items['total'])
        self.assertEqual('D', items['items'][0]['gift'])

    def test_pledge_idempotent_retry(self):
        self.before(2)
        body = {'gift': 'D', 'donor': '林', 'topics': ['助老', '教育'], 'cents': 600}
        result = run(self.path, 'pledge', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'pledge', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_pledge_stale_write(self):
        self.before(3)
        self.denied('pledge', {'gift': 'D', 'donor': '林', 'topics': ['助老', '教育'], 'cents': 600}, 'outdated', expected=0)

    def test_pledges_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'pledges', 'D')
        versions = query(self.path, 'pledges', 'D', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_gift(self):
        self.before(2)
        body = {'gift': 'D', 'donor': '林', 'topics': ['助老', '教育'], 'cents': 600}
        del body['gift']
        self.denied('pledge', body, 'missing')

    def test_gift_locked_after_5(self):
        self.before(5)
        self.denied('pledge', {'gift': 'D', 'donor': '林', 'topics': ['教育'], 'cents': 550}, 'gift_locked')

    def test_donor_locked_after_3(self):
        self.before(3)
        self.denied('pledge', {'gift': 'D', 'donor': '李', 'topics': ['教育'], 'cents': 550}, 'donor_locked')
