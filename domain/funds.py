"""赞助池拨款的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class FundsRecord:
    fund: str
    cause: str
    budget: int
    ratio: int
    ceiling: int
    frozen: int
    paid: int
    free: int
    rev: int

    identity = 'fund'
    schema = """
CREATE TABLE IF NOT EXISTS "funds" (
    "fund" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("fund")) > 0),
    "cause" TEXT NOT NULL CHECK(length(trim("cause")) > 0),
    "budget" INTEGER NOT NULL,
    "ratio" INTEGER NOT NULL,
    "ceiling" INTEGER NOT NULL,
    "frozen" INTEGER NOT NULL,
    "paid" INTEGER NOT NULL,
    "free" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "funds_cause" ON "funds"("cause", "fund");
"""

    def __post_init__(self):
        self.fund = check('fund', self.fund, str)
        self.cause = check('cause', self.cause, str)
        self.budget = check('budget', self.budget, int)
        self.ratio = check('ratio', self.ratio, int)
        self.ceiling = check('ceiling', self.ceiling, int)
        self.frozen = check('frozen', self.frozen, int)
        self.paid = check('paid', self.paid, int)
        self.free = check('free', self.free, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.fund, 'different_record')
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
            self.fund,
            self.cause,
            self.budget,
            self.ratio,
            self.ceiling,
            self.frozen,
            self.paid,
            self.free,
            self.rev,
        )
        db.execute('''
            INSERT INTO "funds" ("fund", "cause", "budget", "ratio", "ceiling", "frozen", "paid", "free", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("fund") DO UPDATE SET
                "cause" = excluded."cause",
                "budget" = excluded."budget",
                "ratio" = excluded."ratio",
                "ceiling" = excluded."ceiling",
                "frozen" = excluded."frozen",
                "paid" = excluded."paid",
                "free" = excluded."free",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            fund=row['fund'],
            cause=row['cause'],
            budget=row['budget'],
            ratio=row['ratio'],
            ceiling=row['ceiling'],
            frozen=row['frozen'],
            paid=row['paid'],
            free=row['free'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "funds" WHERE "fund" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "funds" ORDER BY "fund"')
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
        source = ' FROM "funds" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "fund" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
