from scrapy_playwright.page import PageMethod
from .base import BasePricingSpider
from scrapy import Request
from scrapy.http import Response
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from ..items import ModelPriceItem


class QianwenAIPlatformPricingSpider(BasePricingSpider):
    name='qianwenaiplatform'
    start_urls=['https://platform.qianwenai.com/pricing/api']
    async def start(self):
        for url in self.start_urls:
            yield Request(
                url=url,callback=self.parse,
                meta={
                    'playwright':True,
                    'playwright_page_goto_kwargs':{'wait_until':'domcontentloaded'},
                    'playwright_page_methods':[PageMethod('wait_for_selector','//table[../preceding-sibling::h3[1]/text()="千问模型" or ../preceding-sibling::h3[1]/text()="三方模型"]')],
                }
            )
    def parse(self,response:Response):
        fetched_at=datetime.now(timezone(timedelta(hours=8)))
        source_url=response.url
        tables=response.xpath('//table[../preceding-sibling::h3[1]/text()="千问模型" or ../preceding-sibling::h3[1]/text()="三方模型"]')
        for table in tables:
            trs=table.xpath('./tbody/tr')
            model_slug=None
            column_type=table.xpath('./thead//th[2]/text()').get()
            for tr in trs:                
                tier_min=Decimal('0')
                tier_max='Infinity'
                condition='default'
                if column_type=='输入Token':
                    tier=tr.xpath('./td[not(@class)]/text()').get()
                    if tier=='-':
                        pass
                    elif tier=='输入<=256k':
                        tier_min=Decimal('0')
                        tier_max=Decimal('256000')
                    elif tier=='256k<输入<=1m':
                        tier_min=Decimal('256000')
                        tier_max=Decimal('1000000')
                    elif tier=='输入<=32k':
                        tier_min=Decimal('0')
                        tier_max=Decimal('32000')
                    elif tier=='32k<输入<=256k':
                        tier_min=Decimal('32000')
                        tier_max=Decimal('256000')
                    else:
                        raise ValueError('tier is invalid')
                elif column_type=='时段':
                    period=tr.xpath('./td[not(@class)]/text()').get()
                    if isinstance(period,str):
                        if period=='闲时（22点-次日8点）':
                            condition='offpeak'
                        elif period=='忙时（8点-22点）' or period=='-':
                            condition='default'
                        else:
                            raise ValueError('period is invalid')
                    else:
                        raise TypeError('period not found ')
                else:
                    raise ValueError('column_type is invalid')
                model=tr.xpath('./td[contains(@class,"modelName")]/text()').get()
                if model==None:
                    pass
                else:
                    model_slug=model
                if model_slug==None:
                    raise TypeError('modelname not found')
                tds=tr.xpath('./td[contains(@class,"price")]')
                price_types=('input_miss','output','input_cache_read')
                for td,price_type in zip(tds,price_types):
                    if td.xpath('./span'):
                        temp=td.xpath('./span/span[contains(@class,discountedPrice)]/text()').get()
                        if temp==None:
                            raise TypeError('discountedPrice not found')
                        price=temp
                        original_amount=self.parse_price(price)
                    else:
                        temp=td.xpath('./text()').get()
                        if temp==None:
                            raise TypeError('price not found')
                        price=temp
                        original_amount=self.parse_price(price)
                    item=ModelPriceItem(
                        snapshot_date=getattr(self.crawler,'snapshot_date'),
                        provider_slug='qianwenaiplatform',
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