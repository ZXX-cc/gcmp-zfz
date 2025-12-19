# test_sdk.py
from viewlink_sdk import ViewLinkSDK
import time


def on_connection_changed(status, message):
    print(f"连接状态变化: {status} - {message}")


def on_telemetry_updated(data):
    print(f"遥测数据: Yaw={data['yaw']:.2f}°, Pitch={data['pitch']:.2f}°, Zoom={data['zoom_mag']:.1f}x")


# 使用上下文管理器自动清理
with ViewLinkSDK(dll_path=r"C:\workspace\ViewLink-SDK-2025\bin\win64\ViewLink.dll") as sdk:
    print(f"SDK 版本: {sdk.get_version()}")

    # 设置回调
    sdk.on_connection_changed = on_connection_changed
    sdk.on_telemetry_updated = on_telemetry_updated

    # 连接设备
    ret = sdk.connect_tcp("192.168.0.119", 2000)
    if ret == 0:
        print("连接请求已发送，等待连接...")
        time.sleep(3)  # 等待连接完成

        # 控制云台
        print("向右转...")
        sdk.move(1000, 0)
        time.sleep(2)

        print("停止")
        sdk.stop()
        time.sleep(1)

        print("放大...")
        sdk.zoom_in(5)
        time.sleep(2)
        sdk.stop_zoom()

        print("回到初始位置...")
        sdk.home()
        time.sleep(2)
    else:
        print(f"连接失败: {ret}")

    input("按回车键退出...")
