import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter, NullLocator
from datetime import datetime
from matplotlib.patches import Patch

plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
NAME_MAP={'tencentyun':'腾讯云Tokenhub','qianwenaiplatform':'千问AI平台','kimi':'Kimi开放平台','deepseek':'DeepSeek开放平台'}
ORDER={'tencentyun':1,'qianwenaiplatform':2,'kimi':3,'deepseek':4}
COLORS = {'deepseek': '#1f77b4','kimi': '#ff7f0e','qianwenaiplatform': '#2ca02c','tencentyun': '#d62728'}

def load_wide():
    con = sqlite3.connect("data/price.db")
    df = pd.read_sql(
        sql='''
            select provider_slug, model_slug, price_type,cast(amount as real) as amount
            from price
            where condition='default' and tier_min='0' and price_type in ('input_miss','output')
        ''',
        con=con,
    )
    wide=df.pivot_table(
        index=['provider_slug','model_slug'],
        columns='price_type',
        values='amount',
    ).reset_index()
    con.close()
    return wide

def make_scatter_chart():
    wide=load_wide()
    fig,ax=plt.subplots(figsize=(10,7))
    for name,sub in wide.groupby('provider_slug'):
        jx=1+np.random.uniform(-0.02,0.02,len(sub))
        jy=1+np.random.uniform(-0.02,0.02,len(sub))
        ax.scatter(x=sub['input_miss']*jx,y=sub['output']*jy,color=COLORS[str(name)],label=NAME_MAP[str(name)],alpha=0.7,zorder=ORDER[str(name)])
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
    ax.set_title('国内主流大模型平台 API 价格分布', fontsize=14)
    ax.set_xlabel('输入价（元 / 百万 tokens，未命中缓存）')
    ax.set_ylabel('输出价（元 / 百万 tokens）')
    date=datetime.now().strftime('%Y-%m-%d')
    fig.text(1.02, 0, f'数据来源：各厂商官方定价页 · {date}\n输入价 0.2–26 元\n输出价 0.7–136 元',transform=ax.transAxes,va='bottom',ha='left', fontsize=9, alpha=0.6)
    fig.savefig('figures/input_output_scatter.png',dpi=150,bbox_inches='tight')
    plt.close(fig)

def make_input_barh_chart_topn(n:int|None=None):
    wide=load_wide()
    long=len(wide)
    n=long if n is None or n>=long else n
    top=wide.nlargest(n=n,columns='input_miss',keep='all').reset_index(drop=True)
    n_=len(top)
    fig,ax=plt.subplots(figsize=(12, n * 0.22 + 1.5))
    colors = [COLORS[p] for p in top['provider_slug']]
    y=list(range(n_))
    ax.barh(y, top['input_miss'], color=colors)
    ax.set_yticks(y, labels=top['model_slug'])
    ax.invert_yaxis()
    ax.set_ylim(n_-0.3, -0.7)
    present=list(top['provider_slug'].unique())
    handles=[Patch(color=COLORS[p],label=NAME_MAP[p]) for p in present]
    ax.legend(handles=handles,loc='upper left',bbox_to_anchor=(1.02,1))
    ax.set_xlabel('输入价（元 / 百万 tokens，未命中缓存）')
    date=datetime.now().strftime('%Y-%m-%d')
    fig.text(1.02, 0, f'数据来源：各厂商官方定价页 · {date}\n按输入价从高到低排序（含并列）',transform=ax.transAxes,va='bottom',ha='left', fontsize=9, alpha=0.6)
    title_suffix=' TOP '+str(n) if n!=long else ''
    file_suffix='_top'+str(n) if n!=long else ''
    ax.set_title(f'国内主流大模型平台 API 输入价格{title_suffix}')
    fig.savefig(f'figures/input_barh_chart{file_suffix}',dpi=150,bbox_inches='tight')
    plt.close(fig)

def make_output_barh_chart_topn(n:int|None=None):
    wide=load_wide()
    long=len(wide)
    n=long if n is None or n>=long else n
    top=wide.nlargest(n=n,columns='output',keep='all').reset_index(drop=True)
    n_=len(top)
    fig,ax=plt.subplots(figsize=(12, n * 0.22 + 1.5))
    colors = [COLORS[p] for p in top['provider_slug']]
    y=list(range(n_))
    ax.barh(y, top['output'], color=colors)
    ax.set_yticks(y, labels=top['model_slug'])
    ax.invert_yaxis()
    ax.set_ylim(n_-0.3, -0.7)
    present=list(top['provider_slug'].unique())
    handles=[Patch(color=COLORS[p],label=NAME_MAP[p]) for p in present]
    ax.legend(handles=handles,loc='upper left',bbox_to_anchor=(1.02,1))
    ax.set_xlabel('输出价（元 / 百万 tokens）')
    date=datetime.now().strftime('%Y-%m-%d')
    fig.text(1.02, 0, f'数据来源：各厂商官方定价页 · {date}\n按输出价从高到低排序（含并列）',transform=ax.transAxes,va='bottom',ha='left', fontsize=9, alpha=0.6)
    title_suffix=' TOP '+str(n) if n!=long else ''
    file_suffix='_top'+str(n) if n!=long else ''
    ax.set_title(f'国内主流大模型平台 API 输出价格{title_suffix}')
    fig.savefig(f'figures/output_barh_chart{file_suffix}',dpi=150,bbox_inches='tight')
    plt.close(fig)



