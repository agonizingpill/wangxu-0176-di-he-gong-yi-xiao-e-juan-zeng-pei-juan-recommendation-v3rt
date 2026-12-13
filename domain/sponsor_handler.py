"""赞助池拨款。业务写入与关联状态变更共享一个事务。"""
import collections
from domain.funds import FundsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'funds'
COMMAND = 'sponsor'
TITLE = '赞助池拨款'
INPUTS = {
    'fund': 'str',
    'cause': 'str',
    'budget': 'int',
    'ratio': 'int',
    'ceiling': 'int',
}
OUTPUTS = ['frozen', 'paid', 'free']


def apply(_u, body):
    shape(body, INPUTS)
    fund = check('fund', body['fund'], str)
    cause = check('cause', body['cause'], str)
    budget = check('budget', body['budget'], int)
    ratio = check('ratio', body['ratio'], int)
    ceiling = check('ceiling', body['ceiling'], int)
    rows = _u.rows
    old = _u.one(TABLE, fund)
    require(budget > 0 and 1 <= ratio <= 500 and (ceiling > 0), 'terms')
    frozen = old['frozen'] if old else 0
    paid = old['paid'] if old else 0
    require(not old or cause == old['cause'], 'cause_locked')
    committed = collections.Counter()
    for h in rows('freezes'):
        if h['fund'] == fund and h['phase'] != 'released':
            committed[h['donor']] += h['amount']
    require(max(committed.values(), default=0) <= ceiling, 'donor_cap_in_use')
    free = budget - frozen - paid
    require(free >= 0, 'committed_budget')
    return _u.save(TABLE, {
        'fund': fund,
        'cause': cause,
        'budget': budget,
        'ratio': ratio,
        'ceiling': ceiling,
        'frozen': frozen,
        'paid': paid,
        'free': free,
    })
