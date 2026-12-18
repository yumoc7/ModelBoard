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
from .writer import SQLiteWriter

class SQLiteWriterPipeline:
    @classmethod
    def from_crawler(cls,crawler):
        return cls(getattr(crawler, "writer"))
    def __init__(self,writer) -> None:
        self.writer=writer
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
        self.writer.commit((
            adapter['snapshot_date'],
            adapter['provider_slug'],
            adapter['model_slug'],
            self.parse_price_type(adapter['price_type']),
            adapter['condition'],
            str(adapter['tier_min']),
            str(adapter['tier_max']),
            str(adapter['amount']),
            adapter['currency'],
            adapter['unit'],
            str(adapter['original_amount']),
            adapter['original_currency'],
            adapter['original_unit'],
            adapter['source_url'],
            adapter['fetched_at'].isoformat(),
        ))
        return item
    
