"""
Flask Web 服务
提供排名数据 API 和前端页面渲染
"""
import os
import json
import math
from flask import Flask, render_template, jsonify, request

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'output')

app = Flask(__name__)

# 启动时加载数据到内存
_overall_data = []
_board_data = {}
_top20_data = []


def _load_json(filename):
    path = os.path.join(OUTPUT_DIR, filename)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def init_data():
    """加载所有排名数据到内存"""
    global _overall_data, _board_data, _top20_data

    overall = _load_json('overall_rank.json')
    if overall:
        _overall_data = overall.get('data', [])

    boards = _load_json('board_ranks.json')
    if boards:
        _board_data = boards

    top20 = _load_json('top20_info.json')
    if top20:
        _top20_data = top20


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/rank')
def api_rank():
    """
    返回排名数据
    参数:
        sort: 排序依据 (3d / 5d / 10d), 默认 3d
        board: 板块筛选 (all / 主板 / 创业板 / 科创板 / 北交所 / ST板块), 默认 all
        page: 页码, 默认 1
        per_page: 每页条数, 默认 50
    """
    sort_key = request.args.get('sort', '3d')
    board = request.args.get('board', 'all')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 50))

    # 选择数据源
    if board == 'all':
        data = _overall_data
    else:
        board_entry = _board_data.get(board, {})
        data = board_entry.get('data', []) if isinstance(board_entry, dict) else []

    if not data:
        return jsonify({'total': 0, 'page': 1, 'per_page': per_page, 'pages': 0, 'data': []})

    # 排序
    rank_col = f'rank_{sort_key}'
    ret_col = f'ret_{sort_key}'
    sorted_data = sorted(data, key=lambda x: x.get(rank_col, 99999) or 99999)

    # 分页
    total = len(sorted_data)
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    end = start + per_page
    page_data = sorted_data[start:end]

    return jsonify({
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': total_pages,
        'data': page_data
    })


@app.route('/api/top20')
def api_top20():
    return jsonify(_top20_data if _top20_data else [])


@app.route('/api/summary')
def api_summary():
    """返回各板块统计摘要"""
    summary = {}
    for board_name, board_entry in _board_data.items():
        data = board_entry.get('data', []) if isinstance(board_entry, dict) else []
        summary[board_name] = len(data)
    summary['全部'] = len(_overall_data)
    return jsonify(summary)
