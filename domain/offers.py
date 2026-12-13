"""配捐增益排序的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class OffersRecord:
    quote: str
    gift: str
    ranking: list
    grants: dict
    gift_rev: int
    rev: int

    identity = 'quote'
    schema = """
CREATE TABLE IF NOT EXISTS "offers" (
    "quote" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("quote")) > 0),
    "gift" TEXT NOT NULL CHECK(length(trim("gift")) > 0),
    "ranking" TEXT NOT NULL CHECK(json_valid("ranking") AND json_type("ranking") = 'array'),
    "grants" TEXT NOT NULL CHECK(json_valid("grants") AND json_type("grants") = 'object'),
    "gift_rev" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "offers_gift" ON "offers"("gift", "quote");
"""

    def __post_init__(self):
        self.quote = check('quote', self.quote, str)
        self.gift = check('gift', self.gift, str)
        self.ranking = check('ranking', self.ranking, list)
        self.grants = check('grants', self.grants, dict)
        self.gift_rev = check('gift_rev', self.gift_rev, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.quote, 'different_record')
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
            self.quote,
            self.gift,
            encode(self.ranking),
            encode(self.grants),
            self.gift_rev,
            self.rev,
        )
        db.execute('''
            INSERT INTO "offers" ("quote", "gift", "ranking", "grants", "gift_rev", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("quote") DO UPDATE SET
                "gift" = excluded."gift",
                "ranking" = excluded."ranking",
                "grants" = excluded."grants",
                "gift_rev" = excluded."gift_rev",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            quote=row['quote'],
            gift=row['gift'],
            ranking=decode(row['ranking']),
            grants=decode(row['grants']),
            gift_rev=row['gift_rev'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "offers" WHERE "quote" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "offers" ORDER BY "quote"')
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
        source = ' FROM "offers" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "quote" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
