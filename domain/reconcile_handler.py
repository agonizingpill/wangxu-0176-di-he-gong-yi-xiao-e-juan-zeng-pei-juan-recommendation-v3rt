"""到账核销。业务写入与关联状态变更共享一个事务。"""

from domain.receipts import ReceiptsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'receipts'
COMMAND = 'reconcile'
TITLE = '到账核销'
INPUTS = {
    'receipt': 'str',
    'hold_id': 'str',
    'received': 'int',
}
OUTPUTS = ['outcome']


def apply(_u, body):
    shape(body, INPUTS)
    receipt = check('receipt', body['receipt'], str)
    hold_id = check('hold_id', body['hold_id'], str)
    received = check('received', body['received'], int)
    one = _u.one
    save = _u.save
    old = _u.one(TABLE, receipt)
    h = one('freezes', hold_id)
    require(not old and h and (h['phase'] == 'held'), 'not_pending')
    require(received in (0, one('pledges', h['gift'])['cents']), 'amount_mismatch')
    f = one('funds', h['fund'])
    f['frozen'] -= h['amount']
    outcome = 'paid' if received else 'released'
    h['phase'] = outcome
    f['paid' if received else 'free'] += h['amount']
    require(f['budget'] == f['frozen'] + f['free'] + f['paid'] and f['frozen'] >= 0, 'unbalanced')
    save('funds', f)
    save('freezes', h)
    return _u.save(TABLE, {
        'receipt': receipt,
        'hold_id': hold_id,
        'received': received,
        'outcome': outcome,
    })
