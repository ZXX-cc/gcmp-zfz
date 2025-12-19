# app.py
from flask import Flask, jsonify, request
from flask_cors import CORS
from viewlink_sdk import ViewLinkSDK
import os

app = Flask(__name__)
CORS(app)

# 全局 SDK 实例
sdk = None
_sdk_initialized = False


def init_sdk():
    global sdk, _sdk_initialized
    if not _sdk_initialized:
        dll_path = r"C:\workspace\ViewLink-SDK-2025\bin\win64\ViewLink.dll"
        sdk = ViewLinkSDK(dll_path)
        _sdk_initialized = True
        print(f"SDK 初始化成功，版本: {sdk.get_version()}")


@app.before_request
def before_request():
    """在每次请求前检查并初始化 SDK"""
    if not _sdk_initialized:
        init_sdk()


# 其余代码保持不变...
@app.route('/api/gimbal/connect', methods=['POST'])
def connect():
    """连接云台"""
    data = request.json
    conn_type = data.get('type', 'tcp')

    try:
        if conn_type == 'tcp':
            ip = data.get('ip', '192.168.1.119')
            port = data.get('port', 2000)
            ret = sdk.connect_tcp(ip, port)
        elif conn_type == 'serial':
            port = data.get('port', 'COM3')
            baudrate = data.get('baudrate', 115200)
            ret = sdk.connect_serial(port, baudrate)
        else:
            return jsonify({'error': '不支持的连接类型'}), 400

        return jsonify({
            'success': ret == 0,
            'message': '连接请求已发送' if ret == 0 else f'连接失败: {ret}'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/disconnect', methods=['POST'])
def disconnect():
    """断开连接"""
    try:
        ret = sdk.disconnect()
        return jsonify({'success': ret == 0})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/move', methods=['POST'])
def move():
    """移动云台"""
    data = request.json
    yaw = data.get('yaw', 0)
    pitch = data.get('pitch', 0)

    try:
        ret = sdk.move(yaw, pitch)
        return jsonify({'success': ret == 0})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/stop', methods=['POST'])
def stop():
    """停止移动"""
    try:
        ret = sdk.stop()
        return jsonify({'success': ret == 0})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/home', methods=['POST'])
def home():
    """回初始位置"""
    try:
        ret = sdk.home()
        return jsonify({'success': ret == 0})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/zoom', methods=['POST'])
def zoom():
    """变焦"""
    data = request.json
    direction = data.get('direction', 'in')
    speed = data.get('speed', 5)

    try:
        if direction == 'in':
            ret = sdk.zoom_in(speed)
        else:
            ret = sdk.zoom_out(speed)
        return jsonify({'success': ret == 0})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/zoom/stop', methods=['POST'])
def stop_zoom():
    """停止变焦"""
    try:
        ret = sdk.stop_zoom()
        return jsonify({'success': ret == 0})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gimbal/version', methods=['GET'])
def get_version():
    """获取 SDK 版本"""
    try:
        return jsonify({'version': sdk.get_version()})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
