"""到账核销的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ReceiptsRecord:
    receipt: str
    hold_id: str
    received: int
    outcome: str
    rev: int

    identity = 'receipt'
    schema = """
CREATE TABLE IF NOT EXISTS "receipts" (
    "receipt" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("receipt")) > 0),
    "hold_id" TEXT NOT NULL CHECK(length(trim("hold_id")) > 0),
    "received" INTEGER NOT NULL,
    "outcome" TEXT NOT NULL CHECK(length(trim("outcome")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "receipts_hold_id" ON "receipts"("hold_id", "receipt");
"""

    def __post_init__(self):
        self.receipt = check('receipt', self.receipt, str)
        self.hold_id = check('hold_id', self.hold_id, str)
        self.received = check('received', self.received, int)
        self.outcome = check('outcome', self.outcome, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.receipt, 'different_record')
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
            self.receipt,
            self.hold_id,
            self.received,
            self.outcome,
            self.rev,
        )
        db.execute('''
            INSERT INTO "receipts" ("receipt", "hold_id", "received", "outcome", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("receipt") DO UPDATE SET
                "hold_id" = excluded."hold_id",
                "received" = excluded."received",
                "outcome" = excluded."outcome",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            receipt=row['receipt'],
            hold_id=row['hold_id'],
            received=row['received'],
            outcome=row['outcome'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "receipts" WHERE "receipt" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "receipts" ORDER BY "receipt"')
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
        source = ' FROM "receipts" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "receipt" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
