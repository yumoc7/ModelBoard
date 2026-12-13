from .base import BasePricingSpider
from scrapy import Request
from scrapy.http import Response
from datetime import datetime,timedelta,timezone
from pprint import pprint
from ..items import InputCacheWrite,ModelPriceItem
from scrapy_playwright.page import PageMethod

class KimiPricingSpider(BasePricingSpider):
    name='kimi'
    start_urls=['https://platform.kimi.com/docs/pricing/chat','https://platform.kimi.com/docs/pricing/batch']
    async def start(self):
        for url in self.start_urls:
            yield Request(
                url=url,
                callback=self.parse,
                meta={
                    'playwright':True,
                    'playwright_page_goto_kwargs':{'wait_until':'domcontentloaded'},
                    'playwright_page_methods':[PageMethod('wait_for_selector','table',state='attached',timeout=30000)],
                },
            )           
    def parse(self,response:Response):
        fetched_at=datetime.now(timezone(timedelta(hours=8)))
        source_url=response.url
        item_dict_list=[]
        condition='batch' if '/pricing/batch' in source_url else 'default'
        tables=response.xpath('//table')
        for table in tables:
            for tr in table.xpath('tbody/tr'):
                tr=[''.join(td.xpath('descendant::text()').getall()) for td in tr.xpath('td')]
                model_slug=tr[0]
                for position, price in enumerate(tr[1:]):
                    if price=='—':
                        continue
                    if position==0:
                        price_type='input_miss'
                    elif position==1:
                        price_type='output'
                    elif position==2:
                        price_type='input_cache_read'
                    elif position==3:
                        price_type=InputCacheWrite(ttl=timedelta(seconds=300))
                    elif position==4:
                        price_type=InputCacheWrite(ttl=timedelta(seconds=3600))
                    else:
                        raise ValueError('undected column')
                    original_amount=self.parse_price(price)
                    item_dict_list.append({
                                        'provider_slug':'kimi',
                                        'model_slug':model_slug,
                                        'price_type':price_type,
                                        'condition':condition,
                                        #tier_min
                                        #tier_max
                                        'amount':original_amount,
                                        'currency':'CNY',
                                        'unit':'Mtokens',
                                        'original_amount':original_amount,
                                        'original_currency':'CNY',
                                        'original_unit':'Mtokens',
                                        'source_url':source_url,
                                        'fetched_at':fetched_at,
                    })
        for item in item_dict_list:
            item=ModelPriceItem(**item)
            yield item