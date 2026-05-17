"""
A股量化排名系统 — 数据采集与分析入口

流程:
  1. 初始化 Tushare API 连接
  2. 获取全A股列表
  3. 批量采集近20个交易日行情数据（缓存加速）
  4. 计算 3/5/10 日涨幅，生成全市场和各板块排名
  5. 采集3日涨幅前20的概念和事件信息
  6. 输出 JSON 到 output/ 目录，供 Web 服务读取
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.tushare_config import get_pro
from data.collector import collect_all_data
from analysis.ranker import run_ranking
from info.scraper import enrich_top20_info


def main():
    print("=" * 60)
    print("  A股量化排名系统")
    print("=" * 60)

    # 1. 初始化API
    print("\n[1/4] 初始化 Tushare API 连接...")
    pro = get_pro()

    # 2. 采集行情数据
    print("\n[2/4] 采集全A股近20日行情数据...")
    all_data, stocks_df = collect_all_data(pro)

    # 3. 计算排名
    print("\n[3/4] 计算3/5/10日涨幅排名...")
    full_rank, board_ranks = run_ranking(all_data, stocks_df)

    # 4. 采集前20概念事件
    print("\n[4/4] 采集3日涨幅前20概念与事件...")
    enrich_top20_info(full_rank, pro)

    print("\n" + "=" * 60)
    print("  数据采集与分析完成！")
    print("  运行 python run_web.py 启动浏览器查看排名")
    print("  然后打开 http://localhost:5000")
    print("=" * 60)


if __name__ == '__main__':
    main()
