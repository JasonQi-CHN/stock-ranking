"""
概念与事件信息采集模块
- 针对3日涨幅前20的股票，采集行业概念和重大事件
- 概念：通过 Tushare concept_detail 接口获取
- 事件/讨论：从东方财富股吧抓取热门讨论（反映近期催化事件）
"""
import os
import json
import time
import requests
from bs4 import BeautifulSoup

from config.tushare_config import get_pro

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'output')

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
}


def _get_concept_from_tushare(pro, ts_code):
    """通过 Tushare 获取个股概念板块"""
    try:
        df = pro.concept_detail(ts_code=ts_code)
        if df is not None and len(df) > 0:
            concepts = df['concept_name'].dropna().unique().tolist()
            # 过滤掉纯交易类标签，保留真正的行业/题材概念
            trade_labels = {'转融券标的', '融资融券', '融资标的股', '融券标的股',
                           '沪股通', '深股通', '标普道琼斯A股', '机构重仓'}
            result = [c for c in concepts if c and c not in trade_labels]
            return result[:12]
    except Exception:
        pass
    return []


def _get_guba_hot_posts(ts_code):
    """
    从东方财富股吧抓取热门帖子标题。
    这些帖子通常直接讨论该股票近期事件和涨跌原因。
    """
    parts = ts_code.split('.')
    symbol = parts[0]

    try:
        url = f'https://guba.eastmoney.com/list,{symbol}.html'
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, 'lxml')
        results = []
        for item in soup.select('.articleh3, .title, .note-title')[:8]:
            a_tag = item.select_one('a') if item.name != 'a' else item
            if a_tag:
                title = a_tag.get_text(strip=True)
                href = a_tag.get('href', '')
                if title and len(title) > 5:
                    # 过滤纯灌水帖
                    skip_kw = ['签到', '打卡', '加油', '每日', '报道', '大家好']
                    if not any(kw in title for kw in skip_kw):
                        results.append({
                            'title': title,
                            'source': '东方财富股吧',
                            'datetime': '',
                            'url': f'https://guba.eastmoney.com{href}' if href.startswith('/') else href
                        })
            if len(results) >= 5:
                break
        return results
    except Exception:
        return []


def _get_taoguba_posts(ts_code, stock_name):
    """从淘股吧搜索个股相关帖子"""
    keyword = stock_name or ts_code.split('.')[0]
    try:
        url = f'https://www.taoguba.com.cn/search'
        params = {'keyword': keyword, 'type': 'all'}
        resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, 'lxml')
        results = []
        # 淘股吧搜索结果的多种可能CSS选择器
        for selector in ['.searchArticleList li', '.article_list li', '.list_item', '.content']:
            for item in soup.select(selector)[:5]:
                a_tag = item.select_one('a')
                if a_tag:
                    title = a_tag.get_text(strip=True)
                    if title and len(title) > 5 and keyword in title:
                        results.append({
                            'title': title,
                            'source': '淘股吧',
                            'datetime': '',
                            'url': ''
                        })
            if results:
                break
        return results[:3]
    except Exception:
        return []


def enrich_top20_info(full_rank_df, pro=None):
    """
    对3日涨幅前20的股票采集概念和事件信息。
    返回: top20_info list
    """
    if pro is None:
        pro = get_pro()

    top20 = full_rank_df.head(20)
    results = []

    print("\n采集3日涨幅前20的概念和事件信息...")
    for i, (_, row) in enumerate(top20.iterrows()):
        ts_code = row['ts_code']
        name = row['name']
        industry = row.get('industry', '')
        print(f"  [{i+1}/20] {ts_code} {name}", end='')

        # 1. 概念板块（Tushare API）
        concepts = _get_concept_from_tushare(pro, ts_code)
        print(f" | 概念:{len(concepts)}", end='')

        # 2. 股吧热门讨论（反映近期事件和涨跌原因）
        news = _get_guba_hot_posts(ts_code)
        print(f" | 股吧帖:{len(news)}", end='')

        # 3. 如果股吧帖子不够，补充淘股吧
        if len(news) < 3:
            tg_posts = _get_taoguba_posts(ts_code, name)
            for tp in tg_posts:
                if tp['title'] not in {n['title'] for n in news}:
                    news.append(tp)
            print(f" +淘股吧:{len(tg_posts)}", end='')

        print()

        results.append({
            'ts_code': ts_code,
            'name': name,
            'rank_3d': int(row['rank_3d']),
            'ret_3d': float(row['ret_3d']),
            'industry': industry,
            'concepts': concepts,
            'news': news[:5]
        })

        time.sleep(0.5)  # 限流：避免被网站封IP

    # 保存
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    top20_path = os.path.join(OUTPUT_DIR, 'top20_info.json')
    with open(top20_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, default=str)
    print(f"前20信息已保存: {top20_path}")

    return results
