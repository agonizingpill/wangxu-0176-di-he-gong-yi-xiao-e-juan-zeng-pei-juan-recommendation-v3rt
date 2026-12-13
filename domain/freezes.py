"""配捐预占的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class FreezesRecord:
    hold_id: str
    quote: str
    fund: str
    donor: str
    gift: str
    amount: int
    phase: str
    rev: int

    identity = 'hold_id'
    schema = """
CREATE TABLE IF NOT EXISTS "freezes" (
    "hold_id" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("hold_id")) > 0),
    "quote" TEXT NOT NULL CHECK(length(trim("quote")) > 0),
    "fund" TEXT NOT NULL CHECK(length(trim("fund")) > 0),
    "donor" TEXT NOT NULL CHECK(length(trim("donor")) > 0),
    "gift" TEXT NOT NULL CHECK(length(trim("gift")) > 0),
    "amount" INTEGER NOT NULL,
    "phase" TEXT NOT NULL CHECK(length(trim("phase")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "freezes_quote" ON "freezes"("quote", "hold_id");
CREATE INDEX IF NOT EXISTS "freezes_fund" ON "freezes"("fund", "hold_id");
"""

    def __post_init__(self):
        self.hold_id = check('hold_id', self.hold_id, str)
        self.quote = check('quote', self.quote, str)
        self.fund = check('fund', self.fund, str)
        self.donor = check('donor', self.donor, str)
        self.gift = check('gift', self.gift, str)
        self.amount = check('amount', self.amount, int)
        self.phase = check('phase', self.phase, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.hold_id, 'different_record')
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
            self.hold_id,
            self.quote,
            self.fund,
            self.donor,
            self.gift,
            self.amount,
            self.phase,
            self.rev,
        )
        db.execute('''
            INSERT INTO "freezes" ("hold_id", "quote", "fund", "donor", "gift", "amount", "phase", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("hold_id") DO UPDATE SET
                "quote" = excluded."quote",
                "fund" = excluded."fund",
                "donor" = excluded."donor",
                "gift" = excluded."gift",
                "amount" = excluded."amount",
                "phase" = excluded."phase",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            hold_id=row['hold_id'],
            quote=row['quote'],
            fund=row['fund'],
            donor=row['donor'],
            gift=row['gift'],
            amount=row['amount'],
            phase=row['phase'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "freezes" WHERE "hold_id" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "freezes" ORDER BY "hold_id"')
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
        source = ' FROM "freezes" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "hold_id" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
