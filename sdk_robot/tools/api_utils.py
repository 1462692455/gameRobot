# -*- coding: utf-8 -*-
# @File: tool_util.py
# @Date: 2025/2/24 15:12
# @Email: <zhoulei@66y.com>
"""
api_utils.py - API接口工具函数库
功能概述：
1. 生成时间戳、唯一请求ID等基础数据
2. 实现API签名生成、验证相关功能
3. 提供AES-CBC加解密能力，兼容Go语言版本逻辑
4. 包含字节数据转换等辅助工具函数
"""
import base64  # Base64编解码
import binascii  # 二进制/ASCII转换
import hashlib  # 哈希算法（MD5/SHA256）
import hmac  # HMAC签名
import json  # JSON数据处理
import os  # 操作系统接口（随机数生成）
import uuid  # 唯一标识符生成
from datetime import datetime  # 时间处理

# AES加密相关库
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad, pad  # 填充/去填充处理


# 备用导入（兼容不同的Crypto库安装方式）
# from Cryptodome.Cipher import AES
# from Cryptodome.Util.Padding import unpad, pad


def generate_timestamp():
    """
    生成毫秒级时间戳（13位数字）
    用途：接口请求中的时间戳参数，用于防重放、时效性验证
    返回：
        int: 当前时间的毫秒级时间戳
    """
    return int(datetime.now().timestamp() * 1000)


def generate_trace_id():
    """
    生成唯一请求ID（Trace ID）
    用途：分布式系统中追踪请求链路，日志关联
    返回：
        str: 32位十六进制字符串的UUID4（无连字符）
    """
    return uuid.uuid4().hex


def get_client_signature(app_id):
    """
    生成面向客户端的接口签名（兼容旧版本，加密后将废弃）
    参数：
        app_id (str): 应用唯一标识
    返回：
        str: app_id的MD5哈希值（32位小写十六进制）
    """
    return hashlib.md5(app_id.encode("utf-8")).hexdigest()


def generate_secret(app_id: str, app_version: str, key: str = 'sign') -> str:
    """
    生成签名或加密用的密钥（secret）
    原理：将app_id + app_version + key拼接后做MD5哈希
    参数：
        app_id (str): 应用ID
        app_version (str): 应用版本号
        key (str, optional): 用途标识，'sign'表示签名密钥，'encryption'表示加密密钥，默认值为'sign'
    返回：
        str: 32位小写十六进制的MD5哈希值（密钥字符串）
    """
    # 拼接字符串并编码为UTF-8字节
    raw_str = app_id + app_version + key
    # MD5哈希后返回十六进制字符串
    return hashlib.md5(raw_str.encode('utf-8')).hexdigest()


def generate_signature(json_data: dict, secret: str) -> str:
    """
    生成对外接口的HMAC-SHA256签名
    签名流程：
    1. JSON数据按key排序、无空格分隔符序列化
    2. 使用secret作为密钥进行HMAC-SHA256计算
    3. 结果转为大写十六进制字符串
    参数：
        json_data (dict): 需要签名的请求参数字典
        secret (str): 签名密钥（generate_secret生成）
    返回：
        str: 64位大写十六进制的HMAC-SHA256签名
    异常：
        ValueError: JSON序列化失败时抛出
    """
    try:
        # JSON序列化：按key排序、无空格分隔符、确保ASCII字符
        raw = json.dumps(
            json_data,
            separators=(',', ':'),  # 无空格分隔符
            sort_keys=True,  # 按key排序（保证签名一致性）
            ensure_ascii=False  # 保留非ASCII字符
        ).encode('utf-8')

        # HMAC-SHA256计算签名
        h = hmac.new(secret.encode('utf-8'), raw, hashlib.sha256)
        return h.hexdigest().upper()  # 转为大写返回
    except Exception as e:
        raise ValueError(f"JSON 序列化失败: {e}")


def aes_encrypt(json_data: dict, secret: str) -> str:
    """
    AES-CBC模式加密（兼容Go语言版本逻辑）
    加密流程：
    1. 验证密钥长度（16/24/32字节）
    2. JSON数据序列化
    3. 生成随机IV（16字节）
    4. 数据填充（PKCS7）
    5. AES-CBC加密
    6. IV+密文拼接后Base64URL安全编码（去除末尾等号）
    参数：
        json_data (dict): 需要加密的请求体数据
        secret (str): AES密钥（16/24/32字节，对应AES-128/192/256）
    返回：
        str: Base64URL编码的加密字符串（无末尾等号）
    异常：
        ValueError: 密钥长度无效或加密过程失败时抛出
    """
    # 密钥编码为字节
    secret = secret.encode('utf-8')

    # 验证密钥长度
    if len(secret) not in {16, 24, 32}:
        raise ValueError("无效的AES密钥长度。必须为16、24或32字节")

    # JSON数据序列化
    try:
        raw = json.dumps(
            json_data,
            separators=(',', ':'),
            sort_keys=True,
            ensure_ascii=False
        ).encode('utf-8')
    except Exception as e:
        raise ValueError(f"JSON 序列化失败: {e}")

    # AES-CBC加密
    try:
        # 生成随机IV（初始化向量，16字节）
        iv = os.urandom(AES.block_size)
        # 创建AES-CBC加密器
        cipher = AES.new(secret, AES.MODE_CBC, iv)
        # 数据填充（PKCS7）
        padded_plaintext = pad(raw, AES.block_size)
        # 加密
        ciphertext = cipher.encrypt(padded_plaintext)
        # IV + 密文拼接（解密时需要IV）
        encrypted_data = iv + ciphertext
    except Exception as e:
        raise ValueError(f"AES加密失败: {e}")

    # Base64URL安全编码，去除末尾等号
    return base64.urlsafe_b64encode(encrypted_data).decode().rstrip("=")


def aes_decrypt(cipher_text_base64: str, secret: str) -> str:
    """
    AES-CBC模式解密（兼容Go版本逻辑，标准PKCS7解填充）
    解密流程：
    1. Base64URL解码（补全等号）
    2. 提取IV（前16字节）和密文
    3. AES-CBC解密
    4. 去除PKCS7填充
    5. 解码为UTF-8字符串
    参数：
        cipher_text_base64 (str): Base64URL编码的加密字符串（IV+密文）
        secret (str): AES密钥（16/24/32字节）
    返回：
        str: 解密后的明文字符串（JSON格式）
    异常：
        ValueError: Base64解码失败、密文长度不足、解密失败等情况抛出
    """
    # Base64URL解码（补全缺失的等号）
    try:
        # 计算需要补充的等号数量
        padding = '=' * (-len(cipher_text_base64) % 4)
        # URL安全的Base64解码
        cipher_text = base64.urlsafe_b64decode(cipher_text_base64 + padding)
    except binascii.Error as e:
        raise ValueError("Base64解码失败") from e

    # 验证密文长度（至少包含16字节IV）
    if len(cipher_text) < AES.block_size:
        raise ValueError("密文长度不足，缺少IV")

    # 提取IV（前16字节）和实际密文
    iv = cipher_text[:AES.block_size]
    cipher_text = cipher_text[AES.block_size:]

    # AES-CBC解密
    try:
        # 密钥编码为字节
        secret = secret.encode('utf-8')
        # 创建AES-CBC解密器
        cipher = AES.new(secret, AES.MODE_CBC, iv)
        # 解密
        plaintext_padded = cipher.decrypt(cipher_text)
        # 去除PKCS7填充
        plaintext = unpad(plaintext_padded, AES.block_size)
    except ValueError as e:
        raise ValueError("AES解密失败（密钥/IV/填充错误）") from e
    except (TypeError, KeyError) as e:
        raise ValueError("非法输入参数") from e

    # 解码为UTF-8字符串返回
    return plaintext.decode('utf-8')


def bytes_to_int_list(byte_data: bytes) -> list:
    """
    将字节数据转换为整数列表（用于调试/校验）
    参数：
        byte_data (bytes): 原始字节数据
    返回：
        list: 每个字节对应的整数值列表（0-255）
    """
    return [byte for byte in byte_data]

# 以下为注释掉的备用函数（获取手机验证码）
#
# def get_verification_code(verifyType, phoneNumber=None, token=None, sdkVersion="v1"):
#     """
#     请求手机验证码，并返回验证码。
#
#     :param version: SDK API 版本号
#     :param verifyType: 验证类型 (如 100 登录，101 修改密码，102 验证旧手机号或验证实名信息， 103 绑定手机号， 104 取消注销账号， 105 注销账号验证)
#     :param phoneNumber: 手机号（可选）
#     :param token: 令牌（可选）
#     :return: 返回获取到的验证码
#     """
#     if not phoneNumber and not token:
#         raise ValueError("phoneNumber 和 token 至少需要提供一个")
#
#     url = settings.system.BASE_URL + f'/authClient/{sdkVersion}/mobile/phoneVerifyCodeReq'
#
#     json_data = {
#         "appId": settings.system.APP_ID,
#         "verifyType": verifyType,
#         "captcha": {"ret": 0, "randstr": "@75d",
#                     "ticket": "tr037gFwTUIDnt1UP232GEJLdu4PcNxVKvm4cc6QQQoMKKTWiE7J0fZloNlyRJcn3eqDzpRFBj4IO1mlQSE_-eQZ5bPVIjaoNCQTpBQVlYmYXV10-MPxaefDe7nGnOs7cn3xkzbyzcBBlfE*",
#                     "errorCode": 0}
#     }
#
#     if phoneNumber:
#         json_data["phoneNumber"] = phoneNumber
#     if token:
#         json_data["token"] = token
#
#     game = GameUnitTest()
#     res, res_json = game.send_json_post_request(requester_type="client", url=url, json_data=json_data, encrypt=True,
#                                                 log_console=False)
#     if res and res.status_code == 200:
#         return settings.system.VERIFY_CODE
#     else:
#         return None