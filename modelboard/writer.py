from collections.abc import Callable
from contextvars import Context
from threading import Thread
from typing import Any, Callable, Iterable, Mapping
from queue import Queue
import sqlite3,queue

STOP=object()
BATCH_SIZE=10

class SQLiteWriter(Thread):
    def __init__(self, group: None = None, target: Callable[..., object] | None = None, name: str | None = None, args: Iterable[Any] = (), kwargs: Mapping[str, Any] | None = None, *, daemon: bool | None = None, context: Context | None = None) -> None:
        super().__init__(group, target, name, args, kwargs, daemon=daemon, context=context)
        self._queue=Queue()
    def commit(self,row):
        self._queue.put(row)
    def stop(self):
        self._queue.put(STOP)
        self.join()
    def run(self):
        con=sqlite3.connect('data/price.db',isolation_level=None)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute('begin immediate')
        con.execute(
            'create table if not exists price (' \
            'provider_slug text not null,' \
            'model_slug text not null,' \
            'price_type text not null,' \
            'condition text not null,' \
            'tier_min text not null,' \
            'tier_max text not null,' \
            'amount text not null,' \
            'currency text not null,' \
            'unit text not null,' \
            'original_amount text not null,' \
            'original_currency text not null,' \
            'original_unit text not null,' \
            'source_url text not null,' \
            'fetched_at text not null,' \
            'unique(provider_slug, model_slug, price_type, condition, tier_min, tier_max));'
        )
        con.execute('commit')
        stop=False
        while not stop:
            row=self._queue.get()
            if row == STOP:
                break
            else:
                batch=[row]
            while len(batch)<BATCH_SIZE:
                try:
                    row=self._queue.get_nowait()
                    if row is STOP:
                        stop=True
                        break
                    else:
                        batch.append(row)
                except queue.Empty:
                    break
            con.execute('begin immediate')
            con.executemany(
                'insert into price (provider_slug, model_slug, price_type, condition,tier_min, tier_max, amount, currency, unit,original_amount, original_currency, original_unit,source_url, fetched_at)' \
                'values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)' \
                'ON CONFLICT DO UPDATE SET amount=excluded.amount,' \
                'currency=excluded.currency,' \
                'unit=excluded.unit,' \
                'original_amount=excluded.original_amount,' \
                'original_currency=excluded.original_currency,' \
                'original_unit=excluded.original_unit,' \
                'source_url=excluded.source_url,' \
                'fetched_at=excluded.fetched_at',
                batch
            )
            con.execute('commit')
            