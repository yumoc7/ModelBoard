# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
import sqlite3
from typing import Literal
from .items import InputCacheWrite
from datetime import timedelta

class SQLitePipeline:
    def open_spider(self):
        self.con=sqlite3.connect('data/price.db')
        self.con.execute('create table if not exists price (' \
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
        'unique(provider_slug, model_slug, price_type, condition, tier_min, tier_max));')
    def close_spider(self):
        self.con.commit()
        self.con.close()
    def parse_price_type(self,ptype:Literal['output','input_miss','input_cache_read']|InputCacheWrite):
        def format_ttl(td: timedelta) -> str:
            seconds = int(td.total_seconds())
            h=seconds//3600
            m=(seconds-h*3600)//60
            s=(seconds-h*3600-m*60)
            return f'{h}h{m}m{s}s'
        if isinstance(ptype,str):
            return ptype
        else:
            if ptype.ttl is None:
                return 'input_cache_write'
            return 'input_cache_write:'+format_ttl(ptype.ttl)
    def process_item(self,item):
        adapter=ItemAdapter(item)
        self.con.execute('insert into price (provider_slug, model_slug, price_type, condition,tier_min, tier_max, amount, currency, unit,original_amount, original_currency, original_unit,source_url, fetched_at)' \
        'values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)' \
        'ON CONFLICT DO UPDATE SET amount=excluded.amount,' \
        'currency=excluded.currency,' \
        'unit=excluded.unit,' \
        'original_amount=excluded.original_amount,' \
        'original_currency=excluded.original_currency,' \
        'original_unit=excluded.original_unit,' \
        'source_url=excluded.source_url,' \
        'fetched_at=excluded.fetched_at',
        (adapter['provider_slug'],adapter['model_slug'],self.parse_price_type(adapter['price_type']),adapter['condition'],str(adapter['tier_min']),str(adapter['tier_max']),str(adapter['amount']),adapter['currency'],adapter['unit'],str(adapter['original_amount']),adapter['original_currency'],adapter['original_unit'],adapter['source_url'],adapter['fetched_at'].isoformat())
        )
        self.con.commit()
        return item
    
