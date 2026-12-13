"""配捐预占。业务写入与关联状态变更共享一个事务。"""

from domain.freezes import FreezesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'freezes'
COMMAND = 'freeze'
TITLE = '配捐预占'
INPUTS = {
    'hold_id': 'str',
    'quote': 'str',
    'fund': 'str',
}
OUTPUTS = ['donor', 'gift', 'amount', 'phase']


def apply(_u, body):
    shape(body, INPUTS)
    hold_id = check('hold_id', body['hold_id'], str)
    quote = check('quote', body['quote'], str)
    fund = check('fund', body['fund'], str)
    one = _u.one
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, hold_id)
    q = one('offers', quote)
    require(not old and q and (fund in q['ranking']), 'not_offered')
    gift = q['gift']
    g = one('pledges', gift)
    donor = g['donor']
    require(q['gift_rev'] == g['rev'], 'gift_updated')
    require(not any((h['gift'] == gift and h['phase'] != 'released' for h in rows('freezes'))), 'gift_locked')
    f = one('funds', fund)
    amount, version, _ = q['grants'][fund]
    require(f['rev'] == version and f['free'] >= amount, 'refresh_funds')
    f['frozen'] += amount
    f['free'] -= amount
    phase = 'held'
    save('funds', f)
    return _u.save(TABLE, {
        'hold_id': hold_id,
        'quote': quote,
        'fund': fund,
        'donor': donor,
        'gift': gift,
        'amount': amount,
        'phase': phase,
    })
