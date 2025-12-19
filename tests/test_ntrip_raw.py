import socket
import base64
import time

host = 'gnss.ytcors.cn'
port = 8002
mountpoint = 'RTCM33GRCEJpro'
username = 'ytcors39803'
password = 'fyx72298'

# 创建 socket
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
sock.settimeout(10)

print(f"正在连接 {host}:{port}...")
sock.connect((host, port))
print("✅ TCP 连接成功\n")

# ⭐ 关键修复：严格遵守 NTRIP 1.0 协议
auth = base64.b64encode(f"{username}:{password}".encode('ascii')).decode('ascii')

# 方案1：最简化的请求（某些服务器要求）
request = (
    f"GET /{mountpoint} HTTP/1.0\r\n"
    f"Authorization: Basic {auth}\r\n"
    f"\r\n"
)

print("发送 HTTP 请求:")
print("=" * 60)
print(request)
print("=" * 60)

# 重要：使用 ASCII 编码并一次性发送
sock.sendall(request.encode('ascii'))

print("⏳ 等待响应...\n")

# 读取响应
try:
    sock.settimeout(5)

    # 先读取响应头
    response = b''
    while b'\r\n\r\n' not in response:
        chunk = sock.recv(1)
        if not chunk:
            print("❌ 服务器在发送响应头前关闭连接")
            print(f"已接收: {response}")
            sock.close()
            exit(1)
        response += chunk

    header = response.decode('utf-8', errors='ignore')
    print("服务器响应头:")
    print("=" * 60)
    print(header)
    print("=" * 60)

    if '200 OK' not in header and 'ICY 200 OK' not in header:
        print(f"❌ 服务器拒绝连接")
        sock.close()
        exit(1)

    print("✅ NTRIP 连接成功\n")
    print("开始接收 RTCM 数据...\n")

    # 设置无限超时并接收数据
    sock.settimeout(None)

    total = 0
    count = 0
    start = time.time()

    while True:
        data = sock.recv(4096)
        if not data:
            print("\n连接断开")
            break

        total += len(data)
        count += 1

        if count == 1:
            print(f"✅ 首次接收: {len(data)} bytes")
            print(f"   数据头: {data[:20].hex()}")
            if data[0] == 0xD3:
                print("   ✅ RTCM3 格式确认\n")

        if count % 10 == 0:
            elapsed = time.time() - start
            print(f"📊 总计: {total} bytes, 包数: {count}, 速率: {total / elapsed:.0f} B/s")

except KeyboardInterrupt:
    print("\n\n用户中断")
except socket.timeout:
    print("\n❌ 接收超时")
except Exception as e:
    print(f"\n❌ 错误: {e}")
    import traceback

    traceback.print_exc()
finally:
    sock.close()
