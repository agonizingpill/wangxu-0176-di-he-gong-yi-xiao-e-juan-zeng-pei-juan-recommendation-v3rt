"""小额捐赠意向。业务写入与关联状态变更共享一个事务。"""

from domain.pledges import PledgesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'pledges'
COMMAND = 'pledge'
TITLE = '小额捐赠意向'
INPUTS = {
    'gift': 'str',
    'donor': 'str',
    'topics': 'list',
    'cents': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    gift = check('gift', body['gift'], str)
    donor = check('donor', body['donor'], str)
    topics = check('topics', body['topics'], list)
    cents = check('cents', body['cents'], int)
    rows = _u.rows
    old = _u.one(TABLE, gift)
    require(1 <= cents <= 100000 and topics, 'invalid_pledge')
    require(len(topics) == len(set(topics)), 'repeated_cause')
    require(not old or old['donor'] == donor, 'donor_locked')
    require(not any((h['gift'] == gift and h['phase'] != 'released' for h in rows('freezes'))), 'gift_locked')
    return _u.save(TABLE, {
        'gift': gift,
        'donor': donor,
        'topics': topics,
        'cents': cents,
    })
