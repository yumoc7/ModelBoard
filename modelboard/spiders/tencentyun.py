from .base import BasePricingSpider
from scrapy import Request
from scrapy.http import Response
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from ..items import InputCacheWrite,ModelPriceItem


class TencentyunPricingSpider(BasePricingSpider):
    name='tencentyun'
    start_urls=['https://cloud.tencent.com/document/product/1823/130055']
    async def start(self):
        for url in self.start_urls:
            yield Request(url=url,callback=self.parse)
    def parse(self,response:Response):
        fetched_at=datetime.now(timezone(timedelta(hours=8)))
        source_url=response.url
        table=response.xpath('(//table)[1]')
        trs=table.xpath('./tbody/tr[position()>1]')
        model_slug=None
        price_types=('input_miss','output','input_cache_read',InputCacheWrite(ttl=timedelta(seconds=300)),InputCacheWrite(ttl=timedelta(seconds=3600)))
        for tr in trs:
            model_slug_=tr.xpath('./td[1]//text()').get()
            if model_slug_ is None:
                raise TypeError("model_name not found")
            elif model_slug_=='\ufeff':
                pass
            else:
                model_slug=model_slug_
            if model_slug is None:
                raise TypeError('model_name not found')
            tier=tr.xpath('./td[3]//text()').get()
            tier_min=Decimal('0')
            tier_max='Infinity'
            if tier==None:
                raise TypeError('tier not found')
            elif tier=='-' or tier=='\ufeff':
                pass
            elif tier=='输入长度（0, 512k]':
                tier_min=Decimal('0')
                tier_max=Decimal('512000')
            elif tier=='输入长度 512k+':
                tier_min=Decimal('512000')
            else:
                raise ValueError('tier is invalid')
            condition_=tr.xpath('./td[4]//text()').get()
            condition='default'
            if condition_ is None:
                raise TypeError('condition not found')
            elif condition_=='-' or condition_=='高峰时段':
                pass
            elif condition_=='空闲时段':
                condition='offpeak'
            else:
                raise ValueError('condition is invalid')
            prices=tr.xpath('./td[position()>last()-5]//text()').getall()
            for price,price_type in zip(prices,price_types):
                if price is None:
                    raise TypeError('price not found')
                elif price.strip() in ('', '-', '\ufeff'):
                    continue
                else:
                    original_amount=self.parse_price(price)
                item=ModelPriceItem(
                    snapshot_date=getattr(self.crawler,'snapshot_date'),
                    provider_slug='tencentyun',
                    model_slug=model_slug,
                    price_type=price_type,
                    condition=condition,
                    tier_min=tier_min,
                    tier_max=tier_max,
                    amount=original_amount,
                    currency='CNY',
                    unit='Mtokens',
                    original_amount=original_amount,
                    original_currency='CNY',
                    original_unit='Mtokens',
                    source_url=source_url,
                    fetched_at=fetched_at,
                )
                yield item