#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ViewLink SDK Python 完整封装 - 基于官方头文件
"""
import ctypes
from ctypes import c_char, c_int, c_void_p, c_char_p, CFUNCTYPE, Structure, Union, POINTER
import time
import os
import shutil

# ===== 配置 =====
# SDK_DIR = "/home/ran/ViewLink-SDK-2025/bin/linux-x86_64"
# SDK_DIR = r"Z:\GCMP\gcmp-main\gcmp-libs\ViewLink-SDK-2025\bin\win64"
SDK_DIR = r"Z:\GCMP\gcmp-main\gcmp-libs\ViewLink-SDK-2025\bin\win64"
# GIMBAL_IP = "192.168.0.119"
GIMBAL_IP = "192.168.245.1"
GIMBAL_PORT = 2000

# ===== 切换到 SDK 目录 =====
os.chdir(SDK_DIR)
print(f"[INFO] 当前工作目录: {os.getcwd()}")

# ===== 处理 VLKLog 目录 =====
vlklog_path = os.path.join(SDK_DIR, "VLKLog")
if os.path.exists(vlklog_path):
    print(f"[INFO] 删除已存在的 VLKLog 目录")
    shutil.rmtree(vlklog_path)

# ===== 加载库 =====
# 注意SDK的系统版本对应问题
print("[INFO] 加载 libViewLink.so...")

# viewlink_lib = ctypes.CDLL("./libViewLink.so")
# viewlink_lib = ctypes.CDLL("./ViewLink.dll")
viewlink_lib = ctypes.CDLL("./ViewLink.dll")

print("[OK] 库加载成功\n")


# ===== 定义枚举（从头文件复制）=====
class VLK_CONN_TYPE:
    VLK_CONN_TYPE_SERIAL_PORT = 0x00
    VLK_CONN_TYPE_TCP = 0x01
    VLK_CONN_TYPE_UDP = 0x02


class VLK_SENSOR:
    VLK_SENSOR_VISIBLE1 = 0
    VLK_SENSOR_IR = 1
    VLK_SENSOR_VISIBLE_IR = 2
    VLK_SENSOR_IR_VISIBLE = 3
    VLK_SENSOR_VISIBLE2 = 4


class VLK_TRACK_TEMPLATE_SIZE:
    VLK_TRACK_TEMPLATE_SIZE_AUTO = 0
    VLK_TRACK_TEMPLATE_SIZE_32 = 32
    VLK_TRACK_TEMPLATE_SIZE_64 = 64
    VLK_TRACK_TEMPLATE_SIZE_128 = 128


# ===== 定义结构体（严格按照头文件）=====
class VLK_DEV_IPADDR(Structure):
    _fields_ = [
        ("szIPV4", c_char * 16),  # 注意：是16字节，不是64！
        ("iPort", c_int),
    ]


class VLK_DEV_SERIAL_PORT(Structure):
    _fields_ = [
        ("szSerialPortName", c_char * 16),  # 注意：是16字节
        ("iBaudRate", c_int),
    ]


class ConnParamUnion(Union):
    _fields_ = [
        ("IPAddr", VLK_DEV_IPADDR),
        ("SerialPort", VLK_DEV_SERIAL_PORT),
    ]


class VLK_CONN_PARAM(Structure):
    _fields_ = [
        ("emType", c_int),  # VLK_CONN_TYPE 是 int
        ("ConnParam", ConnParamUnion),
    ]


class VLK_TRACK_MODE_PARAM(Structure):
    _fields_ = [
        ("emTrackTempSize", c_int),  # VLK_TRACK_TEMPLATE_SIZE
        ("emTrackSensor", c_int),  # VLK_SENSOR
    ]


# ===== 定义回调函数类型 =====
ConnStatusCallback = CFUNCTYPE(c_int, c_int, c_char_p, c_int, c_void_p)
DevStatusCallback = CFUNCTYPE(c_int, c_int, c_char_p, c_int, c_void_p)

# ===== 定义函数签名 =====
# 基础函数
viewlink_lib.GetSDKVersion.argtypes = []
viewlink_lib.GetSDKVersion.restype = c_char_p

viewlink_lib.VLK_Init.argtypes = []
viewlink_lib.VLK_Init.restype = c_int

viewlink_lib.VLK_UnInit.argtypes = []
viewlink_lib.VLK_UnInit.restype = None

# 连接函数 - 关键：有3个参数！
viewlink_lib.VLK_Connect.argtypes = [POINTER(VLK_CONN_PARAM), ConnStatusCallback, c_void_p]
viewlink_lib.VLK_Connect.restype = c_int

viewlink_lib.VLK_IsConnected.argtypes = []
viewlink_lib.VLK_IsConnected.restype = c_int

viewlink_lib.VLK_Disconnect.argtypes = []
viewlink_lib.VLK_Disconnect.restype = None

# 回调注册
viewlink_lib.VLK_RegisterDevStatusCB.argtypes = [DevStatusCallback, c_void_p]
viewlink_lib.VLK_RegisterDevStatusCB.restype = None

# 云台控制
viewlink_lib.VLK_Move.argtypes = [c_int, c_int]  # 注意：是 short，但 ctypes 用 c_int
viewlink_lib.VLK_Move.restype = None

viewlink_lib.VLK_Stop.argtypes = []
viewlink_lib.VLK_Stop.restype = None

viewlink_lib.VLK_Home.argtypes = []
viewlink_lib.VLK_Home.restype = None

viewlink_lib.VLK_TurnTo.argtypes = [ctypes.c_double, ctypes.c_double]
viewlink_lib.VLK_TurnTo.restype = None

# 变焦控制
viewlink_lib.VLK_ZoomIn.argtypes = [c_int]
viewlink_lib.VLK_ZoomIn.restype = None

viewlink_lib.VLK_ZoomOut.argtypes = [c_int]
viewlink_lib.VLK_ZoomOut.restype = None

viewlink_lib.VLK_StopZoom.argtypes = []
viewlink_lib.VLK_StopZoom.restype = None

# 跟踪控制
viewlink_lib.VLK_TrackTargetPositionEx.argtypes = [
    POINTER(VLK_TRACK_MODE_PARAM),
    c_int, c_int, c_int, c_int
]
viewlink_lib.VLK_TrackTargetPositionEx.restype = None

viewlink_lib.VLK_DisableTrackMode.argtypes = []
viewlink_lib.VLK_DisableTrackMode.restype = None


# ===== 回调函数实现 =====
@ConnStatusCallback
def conn_status_callback(status, message, msg_len, user_param):
    msg = message.decode('utf-8') if message else ""
    status_map = {
        0: "已连接（废弃）",
        1: "断开连接（废弃）",
        2: "TCP 已连接",
        3: "TCP 已断开",
        4: "串口已连接",
        5: "串口已断开",
    }
    status_text = status_map.get(status, f"未知状态({status})")
    print(f"[连接回调] {status_text} - {msg}")
    return 0


@DevStatusCallback
def dev_status_callback(dev_type, buffer, buf_len, user_param):
    type_map = {
        0: "设备型号",
        1: "设备配置",
        2: "设备遥测数据",
    }
    type_text = type_map.get(dev_type, f"未知类型({dev_type})")
    print(f"[设备回调] {type_text}, 数据长度: {buf_len}")
    return 0


# ===== 主程序 =====
def main():
    print("=" * 70)
    print("ViewLink SDK Python 测试程序 - 官方头文件版本")
    print("=" * 70)

    # 1. 获取 SDK 版本
    version = viewlink_lib.GetSDKVersion()
    print(f"\n[SDK] 版本: {version.decode('utf-8')}")

    # 2. 初始化
    print("\n[1] 初始化 SDK...")
    ret = viewlink_lib.VLK_Init()
    if ret != 0:
        print(f"[ERROR] 初始化失败: {ret}")
        return
    print("[OK] SDK 初始化成功")

    # 3. 注册回调
    print("\n[2] 注册设备状态回调...")
    viewlink_lib.VLK_RegisterDevStatusCB(dev_status_callback, None)
    print("[OK] 回调注册成功")

    # 4. 准备连接参数
    print("\n[3] 准备 TCP 连接参数...")
    param = VLK_CONN_PARAM()

    # 清零结构体
    ctypes.memset(ctypes.byref(param), 0, ctypes.sizeof(param))

    # 设置连接类型
    param.emType = VLK_CONN_TYPE.VLK_CONN_TYPE_TCP

    # 设置 IP 和端口（注意字符串赋值方式）
    ip_bytes = GIMBAL_IP.encode('utf-8')
    param.ConnParam.IPAddr.szIPV4 = ip_bytes
    param.ConnParam.IPAddr.iPort = GIMBAL_PORT

    print(f"    连接类型: TCP (值={param.emType})")
    print(f"    IP地址: {GIMBAL_IP}")
    print(f"    端口: {GIMBAL_PORT}")
    print(f"    结构体大小: {ctypes.sizeof(param)} 字节")

    # 5. 连接设备
    print("\n[4] 连接摄像头...")
    ret = viewlink_lib.VLK_Connect(
        ctypes.byref(param),
        conn_status_callback,
        None
    )
    print(f"    返回值: {ret}")
    if ret != 0:
        print(f"[ERROR] 连接失败: {ret}")
        viewlink_lib.VLK_UnInit()
        return
    print("[OK] 连接命令已发送")

    # 6. 等待连接建立
    print("\n[5] 等待连接建立 (5秒)...")
    for i in range(5, 0, -1):
        print(f"    {i}...", end=' ', flush=True)
        time.sleep(1)
    print("\n")

    # 检查连接状态
    if not viewlink_lib.VLK_IsConnected():
        print("[ERROR] 连接失败，退出")
        viewlink_lib.VLK_UnInit()
        return
    print("[OK] 设备已连接")

    # 7. 测试云台控制
    print("\n[6] 测试云台控制...")

    # 向上移动
    print("    → 向上移动 (速度: 1000)")
    viewlink_lib.VLK_Move(0, 1000)
    time.sleep(5)
    viewlink_lib.VLK_Stop()
    print("       停止")
    time.sleep(1)

    # 向右移动
    print("    → 向右移动 (速度: 1000)")
    viewlink_lib.VLK_Move(1000, 0)
    time.sleep(5)
    viewlink_lib.VLK_Stop()
    print("       停止")
    time.sleep(1)

    # 对角线移动
    print("    → 对角线移动 (右上)")
    viewlink_lib.VLK_Move(700, 700)
    time.sleep(5)
    viewlink_lib.VLK_Stop()
    print("       停止")
    time.sleep(1)

    # 回归零位
    print("    → 回归零位")
    viewlink_lib.VLK_Home()
    time.sleep(3)

    # 8. 测试变焦（可选）
    print("\n[7] 测试变焦...")
    print("    → 放大")
    viewlink_lib.VLK_ZoomIn(5)
    time.sleep(2)
    viewlink_lib.VLK_StopZoom()
    print("       停止")
    time.sleep(1)

    print("    → 缩小")
    viewlink_lib.VLK_ZoomOut(5)
    time.sleep(2)
    viewlink_lib.VLK_StopZoom()
    print("       停止")

    # 9. 清理
    print("\n[8] 断开连接并清理...")
    viewlink_lib.VLK_Disconnect()
    viewlink_lib.VLK_UnInit()
    print("[OK] 清理完成")

    print("\n" + "=" * 70)
    print("测试完成！")
    print("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[中断] 用户取消")
        viewlink_lib.VLK_Disconnect()
        viewlink_lib.VLK_UnInit()
    except Exception as e:
        print(f"\n[异常] {e}")
        import traceback

        traceback.print_exc()