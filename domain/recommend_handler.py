"""配捐增益排序。业务写入与关联状态变更共享一个事务。"""

from domain.offers import OffersRecord as Model
from runtime.validation import require, shape, check

TABLE = 'offers'
COMMAND = 'recommend'
TITLE = '配捐增益排序'
INPUTS = {
    'quote': 'str',
    'gift': 'str',
}
OUTPUTS = ['ranking', 'grants', 'gift_rev']


def apply(_u, body):
    shape(body, INPUTS)
    quote = check('quote', body['quote'], str)
    gift = check('gift', body['gift'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, quote)
    g = one('pledges', gift)
    require(g and (not old), 'quote_identity')
    require(not any((h['gift'] == gift and h['phase'] != 'released' for h in rows('freezes'))), 'already_matched')
    gift_rev = g['rev']
    grants = {}
    for f in rows('funds'):
        if f['cause'] not in g['topics']:
            continue
        used = sum((h['amount'] for h in rows('freezes') if h['donor'] == g['donor'] and h['fund'] == f['fund'] and (h['phase'] != 'released')))
        grant = min(f['free'], f['ceiling'] - used, g['cents'] * f['ratio'] // 100)
        if grant > 0:
            grants[f['fund']] = [grant, f['rev'], g['topics'].index(f['cause'])]
    ranking = sorted(grants, key=lambda k: (-grants[k][0], grants[k][2], k))
    return _u.save(TABLE, {
        'quote': quote,
        'gift': gift,
        'ranking': ranking,
        'grants': grants,
        'gift_rev': gift_rev,
    })
