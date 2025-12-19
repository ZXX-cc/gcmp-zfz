"""
简单的TCP客户端测试 - 连接到机巢模拟器
"""
import socket
import time

HOST = '127.0.0.1'
PORT = 9980

try:
    # 创建TCP连接
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((HOST, PORT))
    print(f"✅ 成功连接到 {HOST}:{PORT}")

    # 接收数据
    print("📡 开始接收数据...\n")

    for i in range(10):
        data = sock.recv(1024)
        if data:
            print(f"[{i + 1}] 收到 {len(data)} 字节: {data.hex()}")
        time.sleep(1)

    sock.close()
    print("\n✅ 测试完成")

except Exception as e:
    print(f"❌ 连接失败: {e}")
