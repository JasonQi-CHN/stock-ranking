"""
涨幅排名模块
- 计算每只股票 3/5/10 日累计涨幅
- 生成全市场排名（每行带三个周期排名和涨幅）
- 按涨跌幅限制板块分组排名
- 输出 JSON 供 Web 消费
"""
import os
import json
import numpy as np
import pandas as pd

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'output')


def _single_stock_returns(group, periods=(3, 5, 10)):
    """计算单只股票的 N 日涨幅，group 已按 trade_date 降序排列"""
    closes = group['close'].values
    if len(closes) <= max(periods):
        return pd.Series({
            'ret_3d': np.nan, 'ret_5d': np.nan, 'ret_10d': np.nan
        })
    latest = closes[0]
    return pd.Series({
        'ret_3d': round((latest / closes[3] - 1) * 100, 2) if len(closes) > 3 else np.nan,
        'ret_5d': round((latest / closes[5] - 1) * 100, 2) if len(closes) > 5 else np.nan,
        'ret_10d': round((latest / closes[10] - 1) * 100, 2) if len(closes) > 10 else np.nan,
    })


def calc_returns(all_data):
    """从原始行情数据计算每只股票的 3/5/10 日涨幅"""
    returns = all_data.groupby('ts_code', sort=False).apply(
        _single_stock_returns, include_groups=False
    ).reset_index()
    returns = returns.dropna(subset=['ret_3d', 'ret_5d', 'ret_10d'], how='all')
    # 过滤掉涨幅异常的数据（单日涨跌幅限制外，考虑北交所30%）
    returns = returns[
        (returns['ret_3d'].abs() <= 120) &
        (returns['ret_5d'].abs() <= 200) &
        (returns['ret_10d'].abs() <= 400)
    ]
    return returns


def build_full_rank(returns_df, stocks_df):
    """
    构建全市场排名表，每只股票包含：
    - 3日/5日/10日 涨幅
    - 3日/5日/10日 排名名次（1=涨幅最高）
    """
    df = returns_df.merge(
        stocks_df[['ts_code', 'symbol', 'name', 'board', 'board_limit', 'industry']],
        on='ts_code', how='left'
    )

    # 三个周期分别排名
    for period, col in [('3d', 'ret_3d'), ('5d', 'ret_5d'), ('10d', 'ret_10d')]:
        rank_col = f'rank_{period}'
        df[rank_col] = df[col].rank(ascending=False, method='min').astype(int)

    # 默认按3日涨幅降序
    df = df.sort_values('ret_3d', ascending=False).reset_index(drop=True)
    return df


def build_board_ranks(full_rank_df):
    """按板块分组，组内独立排名"""
    board_ranks = {}
    for board_name, group in full_rank_df.groupby('board', sort=False):
        board_df = group.copy()
        for period, col in [('3d', 'ret_3d'), ('5d', 'ret_5d'), ('10d', 'ret_10d')]:
            rank_col = f'rank_{period}'
            board_df[rank_col] = board_df[col].rank(ascending=False, method='min').astype(int)
        board_df = board_df.sort_values('ret_3d', ascending=False).reset_index(drop=True)
        board_ranks[board_name] = board_df
    return board_ranks


def _df_to_records(df):
    """将DataFrame转为前端友好的records列表"""
    cols = ['ts_code', 'symbol', 'name', 'board', 'board_limit', 'industry',
            'ret_3d', 'ret_5d', 'ret_10d',
            'rank_3d', 'rank_5d', 'rank_10d']
    available = [c for c in cols if c in df.columns]
    return df[available].to_dict(orient='records')


def save_rankings(full_rank_df, board_ranks):
    """保存排名结果为 JSON 文件"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 全市场排名
    overall_path = os.path.join(OUTPUT_DIR, 'overall_rank.json')
    overall_json = {
        'total': len(full_rank_df),
        'data': _df_to_records(full_rank_df)
    }
    with open(overall_path, 'w', encoding='utf-8') as f:
        json.dump(overall_json, f, ensure_ascii=False, default=str)
    print(f"全市场排名已保存: {overall_path} ({len(full_rank_df)} 条)")

    # 各板块排名
    board_data = {}
    for board_name, board_df in board_ranks.items():
        board_data[board_name] = {
            'total': len(board_df),
            'data': _df_to_records(board_df)
        }
    board_path = os.path.join(OUTPUT_DIR, 'board_ranks.json')
    with open(board_path, 'w', encoding='utf-8') as f:
        json.dump(board_data, f, ensure_ascii=False, default=str)
    print(f"板块排名已保存: {board_path}")


def run_ranking(all_data, stocks_df):
    """执行完整的排名计算并保存"""
    print("计算各股票 3/5/10 日涨幅...")
    returns = calc_returns(all_data)
    print(f"有效涨幅数据: {len(returns)} 只股票")

    print("生成全市场排名...")
    full_rank = build_full_rank(returns, stocks_df)

    print("生成各板块排名...")
    board_ranks = build_board_ranks(full_rank)

    save_rankings(full_rank, board_ranks)

    # 打印前10预览
    print("\n--- 全市场3日涨幅 Top 10 ---")
    top10 = full_rank.head(10)
    for _, r in top10.iterrows():
        print(f"  {r['rank_3d']:>4}  {r['ts_code']:<12} {r['name']:<8} "
              f"3日:{r['ret_3d']:>7.2f}%  5日:{r['ret_5d']:>7.2f}%  10日:{r['ret_10d']:>7.2f}%  [{r['board']}]")

    return full_rank, board_ranks
