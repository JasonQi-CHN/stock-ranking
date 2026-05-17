"""
启动 Web 服务，在浏览器中查看排名数据
"""
import sys
import os
import webbrowser
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from web.app import app, init_data


def open_browser():
    webbrowser.open('http://localhost:5000')


if __name__ == '__main__':
    print("正在加载排名数据...")
    init_data()
    print("启动 Web 服务...")
    threading.Timer(1.0, open_browser).start()
    app.run(host='0.0.0.0', port=5000, debug=False)
