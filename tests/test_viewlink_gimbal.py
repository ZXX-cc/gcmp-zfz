from test_gimbal_base import GimbalBase, GimbalConnectConfig

import ctypes
from ctypes import c_char, c_int, c_void_p, c_char_p, CFUNCTYPE, Structure, Union, POINTER
import time
import os
import shutil



# ===== 配置 =====
# SDK_DIR = "/home/ran/ViewLink-SDK-2025/bin/linux-x86_64"
# SDK_DIR = r"Z:\GCMP\gcmp-main\gcmp-libs\ViewLink-SDK-2025\bin\win64"
SDK_DIR = r"Z:\GCMP\gcmp-main\gcmp-libs\ViewLink-SDK-2025\bin\win64"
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


#品灵初始化配置
SDK_DIR = r"Z:\GCMP\gcmp-main\gcmp-libs\ViewLink-SDK-2025\bin\win64"



class ViewLinkGimbal(GimbalBase):
    def __init__(self, config):
        super().__init__(config)

        self.sdk_lib = viewlink_lib  # 品零SDK库实例
        self._init_sdk()  # 初始化SDK