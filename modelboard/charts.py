import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter, NullLocator
from datetime import datetime
from matplotlib.patches import Patch
from typing import Literal

plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
NAME_MAP={'tencentyun':'腾讯云Tokenhub','qianwenaiplatform':'千问AI平台','kimi':'Kimi开放平台','deepseek':'DeepSeek开放平台'}
ZORDER={'tencentyun':1,'qianwenaiplatform':2,'kimi':3,'deepseek':4}
COLORS = {'deepseek': '#1f77b4','kimi': '#ff7f0e','qianwenaiplatform': '#2ca02c','tencentyun': '#d62728'}

def _load_wide(snapshot_date=None):
    con = sqlite3.connect("data/price.db")
    if not snapshot_date:
        snapshot_date=con.execute('select max(snapshot_date) from price_snapshot').fetchone()[0]
    df = pd.read_sql(
        sql='''
            select provider_slug, model_slug, price_type,cast(amount as real) as amount
            from price_snapshot
            where snapshot_date=? and condition='default' and tier_min='0' and price_type in ('input_miss','output','input_cache_read')
        ''',
        con=con,
        params=(snapshot_date,),
    )
    wide=df.pivot_table(
        index=['provider_slug','model_slug'],
        columns='price_type',
        values='amount',
    ).reset_index()
    wide.attrs['snapshot_date']=snapshot_date
    con.close()
    return wide

def make_scatter_chart(snapshot_date=None):
    wide=_load_wide(snapshot_date)
    snapshot_date=wide.attrs['snapshot_date']
    fig,ax=plt.subplots(figsize=(10,7))
    for name,sub in wide.groupby('provider_slug'):
        jx=1+np.random.uniform(-0.02,0.02,len(sub))
        jy=1+np.random.uniform(-0.02,0.02,len(sub))
        ax.scatter(x=sub['input_miss']*jx,y=sub['output']*jy,color=COLORS[str(name)],label=NAME_MAP[str(name)],alpha=0.7,zorder=ZORDER[str(name)])
    ax.legend(loc='upper left',bbox_to_anchor=(1.02,1))
    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.grid(True, which='major', alpha=0.25)
    ticks = [0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200]
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(FixedLocator(ticks))
        axis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))
        axis.set_minor_locator(NullLocator())
        axis.set_minor_formatter(NullFormatter())
    ax.set_title(f'{snapshot_date} 国内主流大模型平台 API 价格分布', fontsize=14)
    ax.set_xlabel('输入价（元 / 百万 tokens，未命中缓存）')
    ax.set_ylabel('输出价（元 / 百万 tokens）')
    fig.text(1.02, 0, f'数据来源：各厂商官方定价页 · {snapshot_date}\n输入价 {wide["input_miss"].min():g}–{wide["input_miss"].max():g} 元\n输出价 {wide["output"].min():g}–{wide["output"].max():g} 元',transform=ax.transAxes,va='bottom',ha='left', fontsize=9, alpha=0.6)
    fig.savefig('figures/input_output_scatter.png',dpi=150,bbox_inches='tight')
    plt.close(fig)

def _make_barh_chart(df:pd.DataFrame,column,*,xlabel,title_infix,file_prefix,xformatter=None,order='asc',n=None):
    snapshot_date=df.attrs['snapshot_date']
    long=len(df)
    n=long if n is None or n>=long else n
    top=df.nsmallest(n=n,columns=column,keep='all').reset_index(drop=True) if order=='asc' else df.nlargest(n=n,columns=column,keep='all').reset_index(drop=True)
    n=len(top)
    fig,ax=plt.subplots(figsize=(12, n * 0.22 + 1.5))
    colors = [COLORS[p] for p in top['provider_slug']]
    y=list(range(n))
    ax.barh(y, top[column], color=colors)
    ax.set_yticks(y, labels=top['model_slug'])
    ax.invert_yaxis()
    ax.set_ylim(n-0.3, -0.7)
    ax.xaxis.set_major_formatter(xformatter) if xformatter else None
    ax.set_xlabel(xlabel)
    present=list(top['provider_slug'].unique())
    handles=[Patch(color=COLORS[p],label=NAME_MAP[p]) for p in present]
    ax.legend(handles=handles,loc='upper left',bbox_to_anchor=(1.02,1))
    order_zh='升序' if order=='asc' else '降序'
    fig.text(1.02, 0, f'数据来源：各厂商官方定价页 · {snapshot_date}\n按{title_infix}{order_zh}排列（含并列）',transform=ax.transAxes,va='bottom',ha='left', fontsize=9, alpha=0.6)
    title_suffix=(' TOP '+str(n) if n!=long else '')
    file_suffix='_top'+str(n) if n!=long else ''
    ax.set_title(f'{snapshot_date} 国内主流大模型平台 API {title_infix}{order_zh}{title_suffix}')
    fig.savefig(f'figures/{file_prefix}_barh_chart_{order}{file_suffix}',dpi=150,bbox_inches='tight')
    plt.close(fig)

def make_input_barh_chart(snapshot_date=None,n:int|None=None,order:Literal['asc','desc']='asc'):
    df=_load_wide(snapshot_date)
    _make_barh_chart(
        df,'input_miss',
        xlabel='输入价（元 / 百万 tokens，未命中缓存）',
        title_infix='输入价',
        file_prefix='input',
        order=order,
        n=n,
    )

def make_output_barh_chart(snapshot_date=None,n:int|None=None,order:Literal['asc','desc']='asc'):
    df=_load_wide(snapshot_date)
    _make_barh_chart(
        df,'output',
        xlabel='输出价（元 / 百万 tokens）',
        title_infix='输出价',
        file_prefix='output',
        order=order,
        n=n,
    )

def make_cache_ratio_barh_chart(snapshot_date=None,n:int|None=None,order:Literal['asc','desc']='asc'):
    df=_load_wide(snapshot_date)
    if 'input_cache_read' not in df.columns:
        raise ValueError('input_cache_read not in dataframe')
    df=df.dropna(subset=['input_cache_read'])
    df['cache_ratio']=(df['input_cache_read']/df['input_miss']).round(6)
    _make_barh_chart(
        df,'cache_ratio',
        xlabel='（缓存命中价 ÷ 未命中价）',
        title_infix='（缓存命中价 ÷ 未命中价）',
        file_prefix='cache_ratio',
        xformatter=FuncFormatter(lambda x,_: f'{x:.0%}'),
        order=order,
        n=n,
    )


