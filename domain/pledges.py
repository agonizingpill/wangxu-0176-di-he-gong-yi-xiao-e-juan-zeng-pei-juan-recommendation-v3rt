"""小额捐赠意向的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PledgesRecord:
    gift: str
    donor: str
    topics: list
    cents: int
    rev: int

    identity = 'gift'
    schema = """
CREATE TABLE IF NOT EXISTS "pledges" (
    "gift" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("gift")) > 0),
    "donor" TEXT NOT NULL CHECK(length(trim("donor")) > 0),
    "topics" TEXT NOT NULL CHECK(json_valid("topics") AND json_type("topics") = 'array'),
    "cents" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "pledges_donor" ON "pledges"("donor", "gift");
"""

    def __post_init__(self):
        self.gift = check('gift', self.gift, str)
        self.donor = check('donor', self.donor, str)
        self.topics = check('topics', self.topics, list)
        self.cents = check('cents', self.cents, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.gift, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.gift,
            self.donor,
            encode(self.topics),
            self.cents,
            self.rev,
        )
        db.execute('''
            INSERT INTO "pledges" ("gift", "donor", "topics", "cents", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("gift") DO UPDATE SET
                "donor" = excluded."donor",
                "topics" = excluded."topics",
                "cents" = excluded."cents",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            gift=row['gift'],
            donor=row['donor'],
            topics=decode(row['topics']),
            cents=row['cents'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "pledges" WHERE "gift" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "pledges" ORDER BY "gift"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "pledges" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "gift" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
