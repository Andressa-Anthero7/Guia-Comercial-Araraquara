"""Database defaults keep inserts compatible with the previous application version."""
from django.db import models


class RandomUUIDDefault(models.Func):
    function = "gen_random_uuid"
    output_field = models.UUIDField()
    arity = 0

    def as_sqlite(self, compiler, connection, **extra_context):
        # SQLite stores UUIDs as 32 hexadecimal characters. Set RFC 4122 v4 bits.
        return (
            "(lower(hex(randomblob(4)) || hex(randomblob(2)) || '4' || "
            "substr(hex(randomblob(2)), 2) || substr('89ab', (random() & 3) + 1, 1) || "
            "substr(hex(randomblob(2)), 2) || hex(randomblob(6))))",
            [],
        )
