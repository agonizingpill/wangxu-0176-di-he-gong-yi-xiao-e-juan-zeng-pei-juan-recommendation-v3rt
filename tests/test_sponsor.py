from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_sponsor_outcome(self):
        self.before(0)
        result = run(self.path, 'sponsor', {'fund': 'F', 'cause': '教育', 'budget': 1000, 'ratio': 150, 'ceiling': 800})
        for column, expected in {'free': 1000}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'funds', 'F'))

    def test_funds_filter(self):
        self.before(1)
        items = query(self.path, 'funds', criteria={'fund': 'F'})
        self.assertEqual(1, items['total'])
        self.assertEqual('F', items['items'][0]['fund'])

    def test_sponsor_idempotent_retry(self):
        self.before(0)
        body = {'fund': 'F', 'cause': '教育', 'budget': 1000, 'ratio': 150, 'ceiling': 800}
        result = run(self.path, 'sponsor', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'sponsor', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_sponsor_stale_write(self):
        self.before(1)
        self.denied('sponsor', {'fund': 'F', 'cause': '教育', 'budget': 1000, 'ratio': 150, 'ceiling': 800}, 'outdated', expected=0)

    def test_funds_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'funds', 'F')
        versions = query(self.path, 'funds', 'F', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_fund(self):
        self.before(0)
        body = {'fund': 'F', 'cause': '教育', 'budget': 1000, 'ratio': 150, 'ceiling': 800}
        del body['fund']
        self.denied('sponsor', body, 'missing')

    def test_donor_cap_in_use_after_5(self):
        self.before(5)
        self.denied('sponsor', {'fund': 'F', 'cause': '教育', 'budget': 1000, 'ratio': 150, 'ceiling': 700}, 'donor_cap_in_use')

    def test_cause_locked_after_2(self):
        self.before(2)
        self.denied('sponsor', {'fund': 'F', 'cause': '助老', 'budget': 1000, 'ratio': 150, 'ceiling': 800}, 'cause_locked')

    def test_committed_budget_after_5(self):
        self.before(5)
        self.denied('sponsor', {'fund': 'F', 'cause': '教育', 'budget': 700, 'ratio': 150, 'ceiling': 800}, 'committed_budget')
