"""
全A股行情数据采集模块
- 获取A股股票列表
- 按日期批量下载近22个交易日全市场日线数据（仅需~22次API调用）
- 本地Parquet缓存，避免重复下载
- 按涨跌幅限制板块分类
"""
import os
import time
import pandas as pd
from tqdm import tqdm

from config.tushare_config import get_pro

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'cache')
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'output')
CACHE_ALL_DATA = os.path.join(CACHE_DIR, 'all_daily_data.parquet')


def get_all_stocks(pro=None):
    """获取全A股上市股票列表"""
    if pro is None:
        pro = get_pro()
    stocks = []
    for exchange in ['SSE', 'SZSE', 'BSE']:
        df = pro.stock_basic(exchange=exchange, list_status='L',
                             fields='ts_code,symbol,name,area,industry,list_date')
        if df is not None and len(df) > 0:
            stocks.append(df)
    all_stocks = pd.concat(stocks, ignore_index=True)
    all_stocks['list_date'] = pd.to_datetime(all_stocks['list_date'], format='%Y%m%d', errors='coerce')
    print(f"获取到 {len(all_stocks)} 只上市A股")
    return all_stocks


def classify_board(row):
    """根据股票代码和名称判断涨跌幅限制板块"""
    code = row['ts_code']
    name = str(row['name'])

    if 'ST' in name or 'PST' in name:
        return 'ST板块'
    if code.startswith('8') or code.startswith('4'):
        return '北交所'
    if code.startswith('688'):
        return '科创板'
    if code.startswith('300') or code.startswith('301'):
        return '创业板'
    return '主板'


def get_board_limit(board_name):
    """返回板块涨跌幅限制百分比"""
    limits = {'主板': 10, '创业板': 20, '科创板': 20, '北交所': 30, 'ST板块': 5}
    return limits.get(board_name, 10)


def get_trade_dates(pro, n_days=22):
    """获取最近 n_days 个交易日日期列表"""
    today = pd.Timestamp.today().strftime('%Y%m%d')
    df = pro.trade_cal(exchange='SSE', start_date='20200101',
                       end_date=today, is_open=1)
    if df is None or len(df) == 0:
        raise RuntimeError("获取交易日历失败")
    dates = sorted(df['cal_date'].tolist(), reverse=True)[:n_days]
    print(f"最近 {len(dates)} 个交易日: {dates[0]} ~ {dates[-1]}")
    return dates


def collect_all_data(pro=None, force_refresh=False):
    """
    按日期批量采集全A股近22个交易日行情数据。
    每次调用 pro.daily(trade_date=date) 获取当日全市场数据，共~22次API调用。
    返回: (all_data_df, stocks_df)
    """
    if pro is None:
        pro = get_pro()

    os.makedirs(CACHE_DIR, exist_ok=True)

    # 检查缓存
    if not force_refresh and os.path.exists(CACHE_ALL_DATA):
        print(f"从缓存加载行情数据: {CACHE_ALL_DATA}")
        all_data = pd.read_parquet(CACHE_ALL_DATA)
        stocks_df = get_all_stocks(pro)
        stocks_df['board'] = stocks_df.apply(classify_board, axis=1)
        stocks_df['board_limit'] = stocks_df['board'].apply(get_board_limit)
        return all_data, stocks_df

    # 获取股票列表
    stocks_df = get_all_stocks(pro)
    stocks_df['board'] = stocks_df.apply(classify_board, axis=1)
    stocks_df['board_limit'] = stocks_df['board'].apply(get_board_limit)

    # 获取交易日列表
    trade_dates = get_trade_dates(pro, n_days=22)

    # 按日期批量下载
    all_records = []
    for date in tqdm(trade_dates, desc='按日期采集全市场数据'):
        try:
            df = pro.daily(trade_date=date)
            if df is not None and len(df) > 0:
                all_records.append(df)
        except Exception as e:
            print(f"  {date} 获取失败: {e}")
        time.sleep(0.3)

    if not all_records:
        raise RuntimeError("未获取到任何行情数据，请检查API连接")

    all_data = pd.concat(all_records, ignore_index=True)
    all_data = all_data.sort_values(['ts_code', 'trade_date'], ascending=[True, False])

    # 只保留在 stocks_df 中的A股
    valid_codes = set(stocks_df['ts_code'])
    all_data = all_data[all_data['ts_code'].isin(valid_codes)]

    # 缓存
    all_data.to_parquet(CACHE_ALL_DATA, index=False)
    print(f"行情数据已缓存: {CACHE_ALL_DATA}")
    print(f"共 {all_data['ts_code'].nunique()} 只股票, {len(all_data)} 条记录")

    return all_data, stocks_df


if __name__ == '__main__':
    pro = get_pro()
    data, stocks = collect_all_data(pro)
    print(f"\n板块分布:\n{stocks['board'].value_counts()}")
