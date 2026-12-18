from pydantic import BaseModel,Field,ConfigDict
from typing import Literal,Annotated
from decimal import Decimal
from datetime import datetime,timedelta

class InputCacheWrite(BaseModel):
    ttl:timedelta|None=None
class ModelPriceItem(BaseModel):
    model_config=ConfigDict(extra="forbid")
    #快照日期
    snapshot_date:str
    #供应商和模型
    provider_slug:str
    model_slug:str
    #价格类型
    price_type:Literal['output','input_miss','input_cache_read']|InputCacheWrite
    condition:Literal['default','batch','offpeak']='default'
    tier_min:Decimal=Decimal('0') #区间的下限默认是0
    tier_max:Decimal|Literal['Infinity']='Infinity' #区间的上限默认不存在
    #当前价格数据
    amount:Annotated[Decimal,Field(ge=0)]    
    currency:str
    unit:str
    #原始价格数据   
    original_amount:Annotated[Decimal,Field(ge=0)]
    original_currency:str
    original_unit:str
    #数据来源及日期
    source_url:str
    fetched_at:datetime