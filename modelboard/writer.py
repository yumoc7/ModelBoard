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
        self.writer_succeeded=True
    def commit(self,row):
        self._queue.put(row)
    def stop(self):
        self._queue.put(STOP)
        self.join()
    def run(self):
        con=None
        try:
            con=sqlite3.connect('data/price.db',isolation_level=None)
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA busy_timeout=0")
            con.execute('begin immediate')
            con.execute(
                'create table if not exists price_snapshot (' \
                    'snapshot_date text not null,' \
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
                    'unique(snapshot_date, provider_slug, model_slug, price_type, condition, tier_min, tier_max)' \
                ');'
            )
            con.execute('drop table if exists price_staging')
            con.execute(
                'create table price_staging (' \
                    'snapshot_date text not null,' \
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
                    'unique(snapshot_date, provider_slug, model_slug, price_type, condition, tier_min, tier_max)' \
                ');'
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
                    'insert into price_staging (snapshot_date, provider_slug, model_slug, price_type, condition,tier_min, tier_max, amount, currency, unit,original_amount, original_currency, original_unit,source_url, fetched_at)' \
                    'values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    batch
                )
                con.execute('commit')
            # 将暂存表中数据存入快照表中
            if getattr(self,'process_succeeded'):
                con.execute('begin immediate')
                con.execute('delete from price_snapshot where snapshot_date = ?',(getattr(self,"snapshot_date"),))
                con.execute(
                    'insert into price_snapshot select * from price_staging'
                )
                con.execute('drop table price_staging')
                con.execute('commit')
        except:
            self.writer_succeeded=False
            raise
        finally:
            if con is not None:
                con.close()