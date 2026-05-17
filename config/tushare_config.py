"""
Tushare API 初始化配置
统一入口，其他模块通过 get_pro() 获取已配置的 API 实例。
"""
import tushare as ts

TOKEN = 'db89bca23d9440f2d113b0f4a358c11d2dff734eb2bb71d97f317a252dc170ea'
API_URL = 'http://124.220.22.110:8020/'

_pro = None


def get_pro():
    """获取已初始化的 Tushare pro_api 单例"""
    global _pro
    if _pro is None:
        _pro = ts.pro_api(TOKEN)
        _pro._DataApi__http_url = API_URL
    return _pro


if __name__ == '__main__':
    pro = get_pro()
    df = pro.index_basic(limit=5)
    print(df)
    df = ts.pro_bar(api=pro, ts_code="000001.SZ", limit=3)
    print(df)
