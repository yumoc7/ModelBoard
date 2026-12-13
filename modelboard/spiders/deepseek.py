from .base import BasePricingSpider
from scrapy import Request
from scrapy.http import Response
from datetime import datetime,timedelta,timezone
from ..items import ModelPriceItem

class DeepseekPricingSpider(BasePricingSpider):
    name='deepseek'
    async def start(self):
        yield Request(url='https://api-docs.deepseek.com/zh-cn/quick_start/pricing/',callback=self.parse)
    def parse(self,response:Response):
        fetched_at=datetime.now(timezone(timedelta(hours=8)))
        source_url=response.url      
        trs=response.xpath('//table[@style="text-align:center"]/tr')
        models=trs[0].xpath('td[position()>1]/text()').getall()
        trs_list:list[list]=[]
        for tr in trs:
            tr=' '.join(tr.xpath('.//text()').getall()).split()
            if '空闲时段' in tr or '高峰时段' in tr:
                trs_list.append(tr)
        del trs_list[0][:2]
        for tr in trs_list:
            if tr[0]=='百万tokens输入':
                a=tr[0]
                b=tr[1]
                del tr[:2]
                tr.insert(0,a+b)
        for x in range(len(trs_list)):
            if x%2==0:
                tag=trs_list[x][0]
            else:
                tag=trs_list[x-1][0]
                trs_list[x].insert(0,tag)
        item_dict_list=[]
        for tr in trs_list:
            if tr[0]=='百万tokens输入（缓存命中）':
                price_type='input_cache_read'
            elif tr[0]=='百万tokens输入（缓存未命中）':
                price_type='input_miss'
            elif tr[0]=='百万tokens输出':
                price_type='output'
            else:
                raise ValueError(f'未知计费行: {tr[0]}')
            if tr[1]=='空闲时段':
                condition='offpeak'
            elif tr[1]=='高峰时段':
                condition='default'
            else:
                raise ValueError(f'未知计费条件：{tr[1]}')
            for price,model in zip(tr[-2:],models):
                original_amount=self.parse_price(price)
                item_dict_list.append({
                            'provider_slug':'deepseek',
                            'model_slug':model,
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


            
