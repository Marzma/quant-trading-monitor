# Quant Trading Monitor

中文日线监测、信号队列和策略回测工具。默认使用 AAPL、MSFT 演示。无需券商账户，不下单。

## 快速运行

使用 Python 3.11–3.13，在仓库根目录运行以下命令。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python refresh.py
python alerts.py
python compare.py
python month.py
python year.py
```

- refresh.py 从 Yahoo Finance 获取公开日线和 GBPUSD 汇率，写入 daily 目录，生成双均线.html。行情可能滞后或无法获取，运行前请核对数据使用条件。已有缓存可用 python watch.py 离线生成看板。
- alerts.py 首次建立基线，之后按新收盘日更新 daily/alerts.json。只生成本地待发队列。外部发送器确认成功后可用 python alerts.py --sent EVENT_ID MESSAGE_ID 登记。项目不含邮箱、定时任务或发信服务。
- compare.py 生成策略比较.html，month.py 按 21 个交易日生成月度对比，year.py 对比持有、等待和跟随策略，生成一年策略.html。使用英镑模拟收益、下一有效日收盘成交、单边成本 0.15%。月度及年度到期卖出，全期比较按市值计算。窗口重叠，历史表现不保证未来收益。
- run_london.py 是可选外汇示例。从[上游数据目录](https://github.com/je-suis-tm/quant-trading/tree/611b73f2c3f577ac5b28aaa19ac8c43d3236c7a5/data)取得 gbpusd.csv 放到脚本旁，运行 python run_london.py。

## 自定义

在本地创建 local.json，覆盖默认示例。支持美元股票和英镑计价的 .L 标的。均线看板固定使用 20/50，提醒策略按配置分别计算。

```json
{"IBM":["MACD","RSI","BB"],"SPY":["BREAK","MA5-20","MA20-50","MA50-200"]}
```

MACD 使用 12/26/9。RSI14 低于 30 入场、回到 50 退出。BB 使用 20 日布林带下轨和中轨。BREAK 使用前 10 日收盘高点和前 5 日收盘低点。私有设置、缓存、运行记录和生成报告默认排除在版本控制之外。

## 来源

基于 [je-suis-tm/quant-trading](https://github.com/je-suis-tm/quant-trading/tree/611b73f2c3f577ac5b28aaa19ac8c43d3236c7a5) 的研究示例扩展。London Breakout 脚本修改了路径、pandas 索引和图表导出。新增多标的看板、提醒队列和滚动回测。保留 Apache License 2.0，详见 LICENSE。
