"""
param_helper.py - 业务参数辅助生成工具库
@File: param_helper.py
@Date: 2025/4/8 20:54
@Email: wangyuhao@66y.com
功能概述：
1. 生成各类业务场景的唯一标识（user_id、sdk_openid、device_id等）
2. 遵循特定格式规则生成追踪ID（trace_id、purchase_trace_id）
3. 基于基础参数生成函数（handle_parameter）封装业务专属参数生成逻辑
"""
import uuid  # 通用唯一标识符生成

# 导入基础参数生成工具函数
from .handle_parameter import *


def random_user_id():
    """
    生成随机用户ID（6位纯数字）
    用途：业务系统中的用户唯一标识
    返回：
        str: 6位随机数字字符串
    """
    return random_uid(6)


def random_sdk_openid(user_id=None):
    """
    生成随机SDK OpenID（业务唯一标识）
    格式：18位小写字母+数字字符串 + 用户ID（6位数字）
    参数：
        user_id (str/int, optional): 指定用户ID，若不传则随机生成6位用户ID
    返回：
        str: 符合格式的SDK OpenID字符串（总长24位）
    """
    # 若未指定user_id则随机生成，否则使用传入值
    return f"{random_string(18)}{user_id or random_user_id()}"


def random_sdk_unionid():
    """
    生成随机SDK UnionID（跨应用用户唯一标识）
    格式：前缀"wx_union_" + 16位随机数字字符串
    用途：微信开放平台等跨应用场景的用户唯一标识
    返回：
        str: 符合格式的SDK UnionID字符串（总长25位）
    """
    return f"wx_union_{random_uid(16)}"


def random_device_id():
    """
    生成随机设备ID（Device ID）
    格式：32位随机十六进制字符串（0-9, a-f）
    用途：标识用户的终端设备，设备指纹
    返回：
        str: 32位随机十六进制字符串
    """
    return random_hex_code(32)


def random_trace_id():
    """
    生成随机追踪ID（Trace ID）
    格式：32位十六进制字符串的UUID4（无连字符）
    用途：分布式系统中追踪请求链路，日志关联
    返回：
        str: 32位无连字符的UUID4字符串
    """
    return uuid.uuid4().hex


def random_uid(length):
    """
    生成指定长度的纯数字UID（用户标识）
    封装函数：调用random_digits_str实现纯数字字符串生成
    参数：
        length (int): 生成UID的长度
    返回：
        str: 指定长度的纯数字字符串
    """
    return random_digits_str(length)


def random_digits_str(length):
    """
    生成指定长度的纯数字随机字符串
    字符集：0-9的数字
    参数：
        length (int): 生成字符串的长度
    返回：
        str: 指定长度的纯数字字符串
    """
    # 从数字字符集中随机选择指定长度的字符并拼接
    return ''.join(random.choices(string.digits, k=length))


def random_purchase_trace_id():
    """
    生成随机订单追踪ID（Purchase Trace ID）
    格式：符合UUID标准的字符串（带连字符）
    结构：8位-4位-4位-4位-12位 十六进制字符串
    示例：6e04fe57-dfdd-454f-bbc0-0cf412e49968
    用途：订单/支付流程的唯一追踪标识
    返回：
        str: 符合UUID格式的订单追踪ID字符串
    """
    # 按UUID格式拼接不同长度的十六进制字符串
    return f"{random_hex_code(8)}-{random_hex_code(4)}-{random_hex_code(4)}-{random_hex_code(4)}-{random_hex_code(12)}"