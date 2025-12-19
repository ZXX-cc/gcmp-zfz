import os
import logging
from abc import ABCMeta, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Type, Any
import yaml
# from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

#吊舱的抽象类
#应该包括的功能,TCP UDP 串口连接，吊舱的视频编解码，拍照; 基于时间或者字符换等下载特定的照片和视频到指定位置（可以使用FTP）

class GimbalConnectConfig:
    """
    吊舱通用配置类
    支持TCP/串口等多种连接方式，所有品牌共用基础配置
    品牌专属配置可通过继承扩展
    """
    # 基础必填配置
    brand: str  # 吊舱品牌

    # TCP连接配置（网络吊舱用）
    ip: Optional[str] = None
    port: Optional[int] = None

    # 串口连接配置（串口吊舱用）
    serial_port: Optional[str] = None  # 串口路径（如：/dev/ttyUSB0、COM3）
    baudrate: int = 9600  # 串口波特率（默认9600）

    # 通用超时配置
    timeout: int = 10  # 操作超时时间（秒）
    connect_retry: int = 3  # 连接重试次数（默认3次）


class GimbalBase(metaclass=ABCMeta):
    """
    吊舱控制抽象基类
    所有品牌吊舱必须实现以下抽象方法，确保接口统一
    """
    def __init__(self, config):
        self.config = config
        self.connected: bool = False  # 连接状态（默认未连接）
        self.recording: bool = False  # 录像状态（默认未录像）

    @abstractmethod
    def connect(self) -> bool:
        """
        连接吊舱
        支持自动重试（次数由 config.connect_retry 控制）
        :return: 连接成功返回 True
        :raise: PodConnectionError - 连接失败
        """
        pass

    @abstractmethod
    def disconnect(self) -> bool:
        """
        断开吊舱连接
        释放资源，重置状态
        :return: 断开成功返回 True
        :raise: PodConnectionError - 断开失败
        """
        pass

    @abstractmethod
    def start_record(self) -> bool:
        """
        开始录像
        自动生成时间戳文件名，存储到 config.remote_video_dir
        :return: 启动成功返回 True
        :raise: PodConnectionError - 未连接；PodOperationError - 启动失败
        """
        pass

    @abstractmethod
    def stop_record(self) -> str:
        """
        停止录像
        :return: 吊舱端视频文件的完整路径（如：/videos/20251120_100000.mp4）
        :raise: PodConnectionError - 未连接；PodOperationError - 停止失败/未录像
        """
        pass

    @abstractmethod
    def take_photo(self) -> str:
        """
        拍照
        自动生成时间戳文件名，存储到 config.remote_photo_dir
        :return: 吊舱端图片文件的完整路径（如：/photos/20251120_100000.jpg）
        :raise: PodConnectionError - 未连接；PodOperationError - 拍照失败
        """
        pass

    @abstractmethod
    def download_file(self, remote_path: str, local_path: str, overwrite: bool = False) -> str:
        """
        下载吊舱文件到本地
        :param remote_path: 吊舱端文件路径（stop_record/take_photo 的返回值）
        :param local_path: 本地存储路径（目录或文件路径）
                          - 若为目录：自动使用远程文件名
                          - 若为文件路径：直接存储（需确保父目录存在）
        :param overwrite: 是否覆盖本地已存在的文件（默认不覆盖）
        :return: 本地文件的完整路径
        :raise: FileDownloadError - 下载失败；PodConnectionError - 未连接
        """
        pass

    # -------------------------- 可选扩展接口（根据吊舱能力实现） --------------------------
    def move_gimbal(self, horizontal_speed: int, vertical_speed: int) -> bool:
        """
        控制云台移动（可选实现）
        :param horizontal_speed: 水平速度（正负表示方向，范围需参考吊舱文档）
        :param vertical_speed: 垂直速度（正负表示方向，范围需参考吊舱文档）
        :return: 执行成功返回 True
        :raise: PodOperationError - 不支持该功能或执行失败
        """
        # raise PodOperationError(f"品牌 {self.config.brand} 未实现云台移动功能")

    def stop_gimbal(self) -> bool:
        """
        停止云台移动（可选实现）
        :return: 执行成功返回 True
        :raise: PodOperationError - 不支持该功能或执行失败
        """
        # raise PodOperationError(f"品牌 {self.config.brand} 未实现云台停止功能")

    def zoom(self, is_zoom_in: bool, speed: int = 5) -> bool:
        """
        变焦控制（可选实现）
        :param is_zoom_in: True=放大，False=缩小
        :param speed: 变焦速度（范围需参考吊舱文档，默认5）
        :return: 执行成功返回 True
        :raise: PodOperationError - 不支持该功能或执行失败
        """
        # raise PodOperationError(f"品牌 {self.config.brand} 未实现变焦功能")

    def home_gimbal(self) -> bool:
        """
        云台回归零位（可选实现）
        :return: 执行成功返回 True
        :raise: PodOperationError - 不支持该功能或执行失败
        """
        # raise PodOperationError(f"品牌 {self.config.brand} 未实现云台回归零位功能")