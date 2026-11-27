import re
from scrapy import Spider
from decimal import Decimal
from datetime import timedelta
from ..items import ModelPriceItem 

class BasePricingSpider(Spider):
    def __init__(self, name = None, **kwargs):
        super().__init__(name, **kwargs)
    def parse_price(self,text:str)->Decimal:  
        temp=re.search(pattern=r'\d+(?:,\d+)*(?:\.\d+)?',string=text)     
        if temp is None:
            raise ValueError(f'there is no decimal in "{text}"')
        else:
            decimal=temp.group(0)
            decimal=re.sub(pattern=r',',repl=r'',string=decimal)
        return Decimal(decimal)
    def parse_ttl(self,value) -> timedelta:
        UNIT_SECONDS = {'s': 1, 'sec': 1, 'm': 60, 'min': 60, 'h': 3600, 'd': 86400}
        if isinstance(value, timedelta):
            return value
        if isinstance(value, (int, float)):
            return timedelta(seconds=value)
        m = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*([a-zA-Z]+)\s*', str(value))
        if m is None or m.group(2).lower() not in UNIT_SECONDS:
            raise ValueError(f'无法识别的 TTL: {value!r}')
        return timedelta(seconds=float(m.group(1)) * UNIT_SECONDS[m.group(2).lower()])

    