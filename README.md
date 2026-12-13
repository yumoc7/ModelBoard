# ModelBoard

**把国内4家大模型平台口径不一的 API 价格，归一成一份能横向比较的数据。**

Python 3.15 · Scrapy 2.20 · scrapy-playwright · pydantic v2 · SQLite · pandas · matplotlib

## 为什么做这个
大模型 API 按 token 计价，但各家的报价口径几乎都不一样：
- DeepSeek 分**高峰 / 空闲时段**两套价；
- 千问按**输入长度阶梯**计价（≤32k、32k–256k、256k–1m），还有闲时折扣；
- Kimi 区分 **chat 与 batch**，输入价格中还分**缓存写入**，缓存写入按 **5 分钟 / 1 小时**两档 TTL 定价；
- 腾讯云 Tokenhub 把几十个模型**输入**、**输出**、**缓存命中**、**缓存写入**聚合在一张表里，同样带阶梯和峰谷。

于是「同样 100 万 token 输入，谁更便宜」没法直接比。这个项目做三件事：

1. 从四家官方定价页把价格采集下来；
2. 统一成同一组维度，存成可以 join 的二维表；
3. 从表里派生指标、出图，直接回答「谁便宜、便宜多少」。

重点不是「能抓到」，而是把不同口径的价格整理成一份**可比较、可复现**的数据。

## 图片与结论

> 口径：价格统一为「元 / 百万 tokens、默认时段、输入首档」；模型名保留页面原样，不做跨平台归一。腾讯云 TokenHub / 千问页含三方模型，同款模型可能以不同名称出现。

基于 260 条价格记录（62 个平台-型号组合，2026-12-13 快照），先给结论：

1. **价格差两个量级，且输出比输入贵。** 默认时段首档下，输入价 0.2–26 元 / 百万 tokens（跨度 130×，最低为 `qwen3.7-flash`），输出价 0.8–136 元（跨度 170×）；逐模型算，输出价是输入价的 2–6 倍（中位数 4.0 倍，P10–P90 3.0–5.2 倍），只比较输入价会失真。
2. **缓存是输入侧最确定的折扣。** 57 个组合同时提供缓存命中 / 未命中价，比值 0.83%–28.75%，中位数 10%；其中 24 个组合 ≤5%。
3. **跨源数据能对上。** `kimi-k3.1-pro` 在 Kimi 与千问各收录一条，默认时段三项报价完全一致（缓存 1.3 / 输入 13 / 输出 68 元 / 百万 tokens），相当于一次天然的跨源一致性校验。

**图 1｜输入价 vs 输出价（双对数坐标）**

![输入价与输出价分布（双对数坐标）](figures/input_output_scatter.png)

62 个组合全部落在 y = x 上方；±2% 抖动只为让重叠点可见。

**图 2｜输入价最低的 30 个组合**

![输入价升序 TOP30](figures/input_barh_chart_asc_top30.png)

升序 TOP30；`keep='all'` 保留并列，文件名 `top30` 即实际条数。

**图 3｜缓存命中价 ÷ 未命中价（降序 TOP31）**

![缓存命中价 ÷ 未命中价（降序）](figures/cache_ratio_barh_chart_desc_top31.png)

同名双柱是 `kimi-k3.1-pro`：Kimi 与千问各一条、价格一致；比值越低，缓存折扣越大。

## 关键设计

### 1. 数据模型：把不同计价口径压成同一组维度
核心在 [items.py](modelboard/items.py)：每条价格记录 = `(provider, model, price_type, condition, tier)` 五维坐标 + 金额。
```python
class ModelPriceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider_slug: str
    model_slug: str
    price_type: Literal["output", "input_miss", "input_cache_read"] | InputCacheWrite
    condition: Literal["default", "batch", "offpeak"] = "default"
    tier_min: Decimal = Decimal("0")                     # 输入长度区间下界
    tier_max: Decimal | Literal["Infinity"] = "Infinity"  # 上界，Infinity 表示无上界
    amount: Annotated[Decimal, Field(ge=0)]   # 归一化后的价格
    currency: str
    unit: str
    original_amount: Annotated[Decimal, Field(ge=0)]  # 页面原文价格
    original_currency: str
    original_unit: str
    source_url: str
    fetched_at: datetime
```
四个设计点：
1. **`price_type` 是联合类型。** **缓存写入**是一类价格类型，根据 **TTL** 的不同来区分。所以用 `InputCacheWrite(ttl=timedelta(...))` 表达；入库时展开成 `input_cache_write:0h5m0s`、`input_cache_write:1h0m0s`，下游按字符串分组就能比较**同一 TTL 档**的价格（展开逻辑见 [pipelines.py](modelboard/pipelines.py)）。
2. **阶梯用区间。** `tier_min` / `tier_max` 记输入长度区间，`"Infinity"` 表示无上界；千问的 32k / 256k / 1m 和腾讯云的 512k 因此落在同一组列里，不需要每家一套字段。
3. **双层金额。** `amount` 是「拿来比较的归一化值」，`original_*` 保留页面原文。当前四家都是人民币 / 百万 tokens，两者相等；以后遇到美元报价或按千 token 计价时，只改归一化层，表结构和下游图都不用动。
4. **类型即校验。** `Decimal` 避免浮点误差，`ge=0`、`Literal`、`extra="forbid"` 让脏数据在构造 item 时就报错，不会悄悄写进库。

### 2. 四种页面 = 四套解析策略

| 平台 | provider_slug | 抓取方式 | 模型数 | 页面上的坑 |
| --- | --- | --- | --- | --- |
| DeepSeek 开放平台 | `deepseek` | 静态 HTML + XPath | 2 | 高峰 / 空闲时段两套价 |
| Kimi 开放平台 | `kimi` | Playwright 渲染 | 6 | chat / batch 两个页面；缓存写入 5m / 1h |
| 千问 AI 平台 | `qianwenaiplatform` | Playwright 渲染 | 16 | 输入长度阶梯、闲忙时、折扣价 |
| 腾讯云 Tokenhub | `tencentyun` | 静态 HTML + XPath | 38 | 多模型聚合表、合并单元格、BOM 字符 |

四个 spider 共享 [base.py](modelboard/spiders/base.py) 里的数字解析（千分位、货币符号），`—` / `-` 这类缺省值由各 spider 自己按上下文处理，差异都在各自的 `parse` 里：

- **DeepSeek**：页面把「计价项 × 峰谷」拆成两行一组，按「偶数行复用上一行标签」的方式把两块拼回二维表；只认三种行名，遇到新行直接报错。
- **Kimi**：文档站是前端渲染的，用 Playwright 等 `table` 挂载后再取 DOM；chat 与 batch 两个页面分别抓，列位置映射到四种计价项，`—` 视为该模型不提供此项。
- **千问 AI 平台**：同一张表按第二列表头切换语义——`输入Token` 是阶梯，`时段` 是闲忙时；有折扣价时取 `discountedPrice`，而不是划线原价。
- **腾讯云 Tokenhub**：一张大表里混着合并单元格和 `\ufeff`，模型名要向下填充；表格后 5 列依次对应未命中 / 输出 / 缓存读 / 缓存写 5m / 缓存写 1h。

共同取舍：

- **页面结构变了就抛异常，不静默跳过。** 宁可这一次采集失败，也不要产出一份「少了几个模型」却看不出来的数据。

### 3. 一份幂等库，派生出 CSV 和图，结论可复现

- `data/price.db` 是唯一真源。**唯一键** `(provider_slug, model_slug, price_type, condition, tier_min, tier_max)`。  
- 每条记录带 `source_url` 和东八区 `fetched_at`，**可以回溯到具体定价页和采集时刻。**
- 写入走 `ON CONFLICT DO UPDATE`：**重复跑不会产生重复行**，每次只刷新**金额**和 `fetched_at`。  
- CSV 用 `utf-8-sig` 编码（Excel 双击不乱码），13 张图全部由 SQL 查询派生，不手改任何中间数据。
- SQLite 没有 decimal 类型，列统一用 `TEXT` 存 `str(Decimal)`，避免 float 误差；只有画图查询时才 `cast(amount as real)` 转成浮点。

一个小细节：条形图的 `n` 参数用 `nsmallest(..., keep='all')`，会保留与第 n 名并列的所有模型，所以传 20 实际会出 24 或 26 条，图注也标了「含并列」。

## 关键数据（2026-12-13 快照）

| 指标 | 数值 |
| --- | --- |
| 平台 / 定价页 | 4 家 / 5 个 |
| 结构化价格记录 | 260 条（`data/price.db` 与 `data/price.csv` 行数一致） |
| 模型（平台 × 型号） | 62 个（61 个不同型号名；`kimi-k3.1-pro` 在 Kimi 与千问各一条） |
| 计费类型 | 5 种：`input_miss`、`output`、`input_cache_read`、`input_cache_write:0h5m0s`、`input_cache_write:1h0m0s` |
| 计费条件 | 3 种：`default` 205 条、`offpeak` 39 条、`batch` 16 条 |
| 阶梯价记录 | 21 条（`tier_min` / `tier_max` 非默认值） |
| 图表 | 13 张 PNG（散点 1 张 + 3 类横向条形图各 4 个变体） |
| 采集时间 | 2026-12-13 10:33:26–10:33:31（+08:00） |

## 数据来源

| 平台（spider） | 定价页 | 模型数 | 价格记录 |
| --- | --- | --- | --- |
| 腾讯云 TokenHub（`tencentyun`） | https://cloud.tencent.com/document/product/1823/130055 | 38 | 142 |
| 千问 AI 平台（`qianwenaiplatform`） | https://platform.qianwenai.com/pricing/api | 16 | 66 |
| Kimi 开放平台（`kimi`） | https://platform.kimi.com/docs/pricing/chat 与 /batch（2 页） | 6 | 40 |
| DeepSeek 开放平台（`deepseek`） | https://api-docs.deepseek.com/zh-cn/quick_start/pricing/ | 2 | 12 |
| 合计 | 5 个页面 | 62 | 260 |

## 技术架构

```mermaid
flowchart LR
    subgraph 采集层
        T[tencentyun<br/>静态表格]
        Q[qianwenaiplatform<br/>Playwright]
        K[kimi<br/>Playwright]
        D[deepseek<br/>静态表格]
    end
    T --> I[ModelPriceItem<br/>Pydantic + Decimal]
    Q --> I
    K --> I
    D --> I
    I --> P[SQLitePipeline<br/>UNIQUE + UPSERT]
    P --> DB[(data/price.db)]
    DB --> E[export.py<br/>data/price.csv]
    DB --> C[charts.py<br/>figures/*.png]
```

`settings.py` 把 `https` 的下载处理器换成 `scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler`，只有 `qianwenaiplatform`、`kimi` 的 Request 带 `meta["playwright"]=True`，另外两个 spider 走普通 HTTP。

## 目录结构

```
ModelBoard/
├── start.py                     # 一键入口：4 spider → 入库 → CSV → 13 张图
├── scrapy.cfg                   # Scrapy 配置入口（default = modelboard.settings）
├── pyproject.toml / uv.lock     # 依赖声明与锁定
├── data/
│   ├── price.csv                # 采集快照：260 行数据 + 表头，11 列，UTF-8 BOM
│   └── price.db                 # price.db 随仓库提交，克隆后可直接用它复现图表
├── figures/                     # 13 张 PNG（散点 1 + 3 类条形图 × 4 变体）
└── modelboard/
    ├── items.py                 # Pydantic Item 与 InputCacheWrite
    ├── pipelines.py             # SQLitePipeline：建表 + UPSERT + TTL 序列化
    ├── settings.py              # robots / 并发 / 延迟 / Playwright 处理器
    ├── export.py                # SQLite → CSV
    ├── charts.py                # 散点 + 输入 / 输出 / 缓存比率条形图
    ├── utils.py                 # Playwright 资源拦截函数
    ├── middlewares.py           # Scrapy 模板中间件（未启用）
    └── spiders/
        ├── base.py              # parse_price：文本 → Decimal
        ├── tencentyun.py
        ├── qianwenAIplatform.py
        ├── kimi.py
        └── deepseek.py
```

## 快速开始

要求：Python 3.15+（`pyproject.toml`）、[uv](https://docs.astral.sh/uv/)、Playwright 的 Chromium（跑 `kimi` / `qianwenaiplatform` 两个 SPA 页面必需）。

```bash
# 在仓库根目录执行
uv sync
uv run playwright install chromium   # 本机未安装浏览器时执行一次
uv run python start.py
```

`start.py` 会并发启动 4 个 spider，边采集边逐条入库；全部结束后导出 CSV、生成 13 张 PNG。离线可直接看已提交的 DB / CSV / PNG，重跑需联网，其中 kimi / 千问两页需 Chromium。`price.db` 会被写入 / 更新，CSV 与 PNG 会被覆盖；`price.db`、`price.csv` 是随仓库提交的快照。

只跑单个 spider（只写库，不导出、不出图）：

```bash
uv run scrapy crawl tencentyun      # 也可换成 kimi / qianwenaiplatform / deepseek
```

必须在仓库根目录运行：`data/price.db`、`data/price.csv`、`figures/` 都是相对路径。

**验证点（只读）**：

```bash
uv run python -c "print(sum(1 for _ in open('data/price.csv', encoding='utf-8-sig')))"  # 261
uv run python -c "from pathlib import Path; print(len(list(Path('figures').glob('*.png'))))"  # 13
```

`data/price.csv` 应为 261 行（260 条数据 + 表头）；`figures/` 应为 13 个 PNG。若行数不符或某个 spider 抛 `TypeError` / `ValueError`，通常说明页面改版、解析规则需要更新。

## 合规与稳定性

- `ROBOTSTXT_OBEY = True`；`CONCURRENT_REQUESTS_PER_DOMAIN = 1` + `DOWNLOAD_DELAY = 1`，同一域名约 1 请求 / 秒。
- 只抓 5 个公开定价页，不处理登录态、验证码，不做任何绕过。
- Playwright 只加载必要资源（拦截图片 / 媒体 / 字体），减少目标站点压力。
- 数据仅用于学习与比价，价格以官方页面为准；每条记录保留来源 URL 与采集时间。
- 单机单进程采集，无自定义重试与告警，解析失败直接抛异常，依赖日志发现页面改版。

## 已知局限与后续规划

**现存局限**

- 只覆盖 4 家平台 5 个页面，样本有限；解析是硬编码 XPath / 列位置，页面改版就会失效，没有兜底策略。
- 无定时调度、无历史价格快照：重复采集是覆盖式 UPSERT，只保留最新价格和采集时间。
- 无自动化测试：`pyproject.toml` 的 dev 依赖里有 pytest / ruff，但仓库暂无测试用例。
- 图表只可视化 `condition='default'` + `tier_min='0'` + 3 类价型（`input_miss`/`output`/`input_cache_read`，共 181 条，含 9 条首档阶梯）；其余 79 条未入图：`batch`/`offpeak` 55 条、非首档阶梯 12 条（`tier_min>0`，均为 default）、默认时段缓存写入价 12 条（`input_cache_write:*`）。
- 图表依赖 `Microsoft YaHei` 字体（Windows 自带），其他系统需改 `charts.py` 的 `font.sans-serif`。
- 未做汇率 / 单位换算：当前 4 家全部是 `CNY` / `Mtokens`，`original_*` 字段暂与 `amount` 相同。
- 无代理池、无分布式、无 Web 看板。

**后续规划**

- 定时采集 + 历史价格表，观察调价趋势；用保存的页面 HTML 写 pytest 离线用例，防止解析回归。
- 增加更多平台与计费维度；Docker 化部署；用 Redis 做去重 / 任务队列（作者了解，尚未用于本项目）。
- 用 Streamlit / FastAPI 做比价看板。

## 作者

- 中国石油大学（华东）· 数据科学与大数据技术 · 大二
- 求职方向：爬虫 / 数据采集方向寒假实习
- 本项目实践：Python、Scrapy、scrapy-playwright、Pydantic、SQLite、pandas、matplotlib、Git
- 独立完成：采集/建模/可视化
- 其他：了解Linux 常用命令，Selenium、Redis、Docker 基础，C/C++ 基础。
- GitHub：[@yumoc7](https://github.com/yumoc7)
