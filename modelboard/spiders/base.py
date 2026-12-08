import re
from scrapy import Spider
from decimal import Decimal
from datetime import timedelta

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

    