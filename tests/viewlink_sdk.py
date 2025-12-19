# viewlink_sdk.py
import ctypes
from ctypes import *
import os
from enum import IntEnum
from typing import Callable, Optional
import threading


class VLKConnType(IntEnum):
    """连接类型"""
    TCP = 0
    SERIAL_PORT = 1
    UDP = 2


class VLKConnStatus(IntEnum):
    """连接状态"""
    DISCONNECTED = 0
    CONNECTING = 1
    CONNECTED = 2
    CONNECT_FAILED = 3


class VLKSensorType(IntEnum):
    """传感器类型"""
    VISIBLE1 = 0
    INFRARED1 = 1
    VISIBLE2 = 2
    INFRARED2 = 3
    FUSION = 4


class VLKDevStatusType(IntEnum):
    """设备状态类型"""
    MODEL = 0
    VERSION = 1
    DEVICE_ID = 2
    SERIAL_NO = 3
    TELEMETRY = 4
    CONFIG = 5
    AI_INFO = 6


# 定义结构体
class VLK_CONN_PARAM_IPAddr(ctypes.Structure):
    _fields_ = [
        ("szIPV4", c_char * 32),
        ("iPort", c_int)
    ]


class VLK_CONN_PARAM_SerialPort(ctypes.Structure):
    _fields_ = [
        ("szSerialPort", c_char * 64),
        ("iBaudRate", c_int)
    ]


class VLK_CONN_PARAM_Union(ctypes.Union):
    _fields_ = [
        ("IPAddr", VLK_CONN_PARAM_IPAddr),
        ("SerialPort", VLK_CONN_PARAM_SerialPort)
    ]


class VLK_CONN_PARAM(ctypes.Structure):
    _fields_ = [
        ("emType", c_int),
        ("ConnParam", VLK_CONN_PARAM_Union)
    ]


class VLK_DEV_TELEMETRY(ctypes.Structure):
    """设备遥测数据"""
    _fields_ = [
        ("dYaw", c_double),
        ("dPitch", c_double),
        ("dRoll", c_double),
        ("emSensorType", c_int),
        ("emTrackerStatus", c_int),
        ("dTargetLat", c_double),
        ("dTargetLng", c_double),
        ("dTargetAlt", c_double),
        ("dDroneLat", c_double),
        ("dDroneLng", c_double),
        ("dDroneAlt", c_double),
        ("dFov", c_double),
        ("dZoomMagTimes", c_double),
        ("sLaserDistance", c_short),
        ("emIRColor", c_int),
        ("emRecordMode", c_int),
        # ... 更多字段根据实际需要添加
    ]


# 回调函数类型
ConnStatusCallback = ctypes.CFUNCTYPE(c_int, c_int, c_char_p, c_int, c_void_p)
DevStatusCallback = ctypes.CFUNCTYPE(c_int, c_int, c_char_p, c_int, c_void_p)


class ViewLinkSDK:
    """ViewLink SDK Python 封装"""

    def __init__(self, dll_path: str = None):
        """初始化 SDK

        Args:
            dll_path: DLL 文件路径，默认为当前目录下的 ViewLink.dll
        """
        if dll_path is None:
            dll_path = os.path.join(os.getcwd(), "ViewLink.dll")

        if not os.path.exists(dll_path):
            raise FileNotFoundError(f"找不到 DLL 文件: {dll_path}")

        # 加载 DLL
        self.dll = ctypes.CDLL(dll_path)

        # 设置函数签名
        self._setup_functions()

        # 回调函数引用（防止被垃圾回收）
        self._conn_callback = None
        self._dev_callback = None

        # 用户回调
        self.on_connection_changed: Optional[Callable] = None
        self.on_telemetry_updated: Optional[Callable] = None
        self.on_model_info: Optional[Callable] = None

        # 线程锁
        self._lock = threading.Lock()

        # 初始化 SDK
        self._create_log_folder()
        ret = self.dll.VLK_Init()
        if ret != 0:
            raise RuntimeError(f"SDK 初始化失败: {ret}")

        # 注册内部回调
        self._register_callbacks()

    def _create_log_folder(self):
        """创建日志文件夹"""
        log_dir = os.path.join(os.getcwd(), "VLKLog")
        os.makedirs(log_dir, exist_ok=True)

    def _setup_functions(self):
        """设置函数签名"""
        # VLK_Init
        self.dll.VLK_Init.argtypes = []
        self.dll.VLK_Init.restype = c_int

        # VLK_UnInit
        self.dll.VLK_UnInit.argtypes = []
        self.dll.VLK_UnInit.restype = c_int

        # VLK_Connect
        self.dll.VLK_Connect.argtypes = [POINTER(VLK_CONN_PARAM), ConnStatusCallback, c_void_p]
        self.dll.VLK_Connect.restype = c_int

        # VLK_Disconnect
        self.dll.VLK_Disconnect.argtypes = []
        self.dll.VLK_Disconnect.restype = c_int

        # VLK_RegisterDevStatusCB
        self.dll.VLK_RegisterDevStatusCB.argtypes = [DevStatusCallback, c_void_p]
        self.dll.VLK_RegisterDevStatusCB.restype = c_int

        # VLK_Move
        self.dll.VLK_Move.argtypes = [c_int, c_int]
        self.dll.VLK_Move.restype = c_int

        # VLK_Stop
        self.dll.VLK_Stop.argtypes = []
        self.dll.VLK_Stop.restype = c_int

        # VLK_Home
        self.dll.VLK_Home.argtypes = []
        self.dll.VLK_Home.restype = c_int

        # VLK_ZoomIn
        self.dll.VLK_ZoomIn.argtypes = [c_int]
        self.dll.VLK_ZoomIn.restype = c_int

        # VLK_ZoomOut
        self.dll.VLK_ZoomOut.argtypes = [c_int]
        self.dll.VLK_ZoomOut.restype = c_int

        # VLK_StopZoom
        self.dll.VLK_StopZoom.argtypes = []
        self.dll.VLK_StopZoom.restype = c_int

        # GetSDKVersion
        self.dll.GetSDKVersion.argtypes = []
        self.dll.GetSDKVersion.restype = c_char_p

    def _register_callbacks(self):
        """注册内部回调"""

        @ConnStatusCallback
        def _conn_status_cb(status, message, msg_len, user_param):
            if message:
                msg = message[:msg_len].decode('utf-8', errors='ignore')
            else:
                msg = ""

            print(f"[SDK] 连接状态: {VLKConnStatus(status).name}, 消息: {msg}")

            if self.on_connection_changed:
                try:
                    self.on_connection_changed(status, msg)
                except Exception as e:
                    print(f"[错误] 用户回调异常: {e}")

            return 0

        @DevStatusCallback
        def _dev_status_cb(status_type, buffer, buf_len, user_param):
            try:
                if status_type == VLKDevStatusType.TELEMETRY:
                    # 解析遥测数据
                    telemetry = ctypes.cast(buffer, POINTER(VLK_DEV_TELEMETRY)).contents
                    data = {
                        'yaw': telemetry.dYaw,
                        'pitch': telemetry.dPitch,
                        'roll': telemetry.dRoll,
                        'sensor_type': VLKSensorType(telemetry.emSensorType).name,
                        'zoom_mag': telemetry.dZoomMagTimes,
                        'fov': telemetry.dFov,
                        'laser_distance': telemetry.sLaserDistance,
                    }

                    if self.on_telemetry_updated:
                        self.on_telemetry_updated(data)

                elif status_type == VLKDevStatusType.MODEL:
                    model = buffer[:buf_len].decode('utf-8', errors='ignore')
                    print(f"[SDK] 设备型号: {model}")
                    if self.on_model_info:
                        self.on_model_info(model)

                elif status_type == VLKDevStatusType.VERSION:
                    version = buffer[:buf_len].decode('utf-8', errors='ignore')
                    print(f"[SDK] 固件版本: {version}")

            except Exception as e:
                print(f"[错误] 设备状态回调异常: {e}")

            return 0

        # 保存引用
        self._conn_callback = _conn_status_cb
        self._dev_callback = _dev_status_cb

        # 注册设备状态回调
        self.dll.VLK_RegisterDevStatusCB(self._dev_callback, None)

    def get_version(self) -> str:
        """获取 SDK 版本"""
        return self.dll.GetSDKVersion().decode('utf-8')

    def connect_tcp(self, ip: str, port: int = 2000) -> int:
        """TCP 连接

        Args:
            ip: IP 地址
            port: 端口号

        Returns:
            0 表示成功
        """
        with self._lock:
            conn_param = VLK_CONN_PARAM()
            conn_param.emType = VLKConnType.TCP
            conn_param.ConnParam.IPAddr.szIPV4 = ip.encode('utf-8')
            conn_param.ConnParam.IPAddr.iPort = port

            return self.dll.VLK_Connect(byref(conn_param), self._conn_callback, None)

    def connect_serial(self, port: str, baudrate: int = 115200) -> int:
        """串口连接

        Args:
            port: 串口名称 (如 COM3 或 /dev/ttyUSB0)
            baudrate: 波特率

        Returns:
            0 表示成功
        """
        with self._lock:
            conn_param = VLK_CONN_PARAM()
            conn_param.emType = VLKConnType.SERIAL_PORT
            conn_param.ConnParam.SerialPort.szSerialPort = port.encode('utf-8')
            conn_param.ConnParam.SerialPort.iBaudRate = baudrate

            return self.dll.VLK_Connect(byref(conn_param), self._conn_callback, None)

    def disconnect(self) -> int:
        """断开连接"""
        with self._lock:
            return self.dll.VLK_Disconnect()

    def move(self, yaw_speed: int, pitch_speed: int) -> int:
        """移动云台

        Args:
            yaw_speed: 航向速度 (-2000 ~ 2000, 单位 0.01°/s)
            pitch_speed: 俯仰速度 (-2000 ~ 2000)

        Returns:
            0 表示成功
        """
        return self.dll.VLK_Move(yaw_speed, pitch_speed)

    def stop(self) -> int:
        """停止移动"""
        return self.dll.VLK_Stop()

    def home(self) -> int:
        """回到初始位置"""
        return self.dll.VLK_Home()

    def zoom_in(self, speed: int = 5) -> int:
        """放大

        Args:
            speed: 速度 (1-8)
        """
        return self.dll.VLK_ZoomIn(speed)

    def zoom_out(self, speed: int = 5) -> int:
        """缩小

        Args:
            speed: 速度 (1-8)
        """
        return self.dll.VLK_ZoomOut(speed)

    def stop_zoom(self) -> int:
        """停止变焦"""
        return self.dll.VLK_StopZoom()

    def cleanup(self):
        """清理资源"""
        self.disconnect()
        self.dll.VLK_UnInit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
