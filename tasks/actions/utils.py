# -*- coding: utf-8 -*-
"""
网络通信工具模块
功能说明：
1. 提供AES/XXTEA加密解密、DEFLATE压缩解压功能
2. 实现网络数据包的打包（上行）和解包（下行）逻辑
3. 提供心跳协程、数据接收协程等网络通信基础功能
4. 兼容RSA密钥交换、AES加密通信、XXTEA备用加密等多种通信方式
"""
# 导入日志模块（注意：venv模块实际无logger，应为logging模块，此处保留原代码）
from venv import logger

# 加密相关依赖
import xxtea  # XXTEA对称加密算法
import random  # 生成随机数
import xxhash  # xxhash哈希算法，用于数据包校验
import struct  # 字节打包/解包，处理二进制数据
import zlib  # DEFLATE压缩解压
import gevent  # 协程库，处理异步通信
import time  # 时间相关操作
from .yldr_netpackets import Packet  # 数据包定义模块

# 系统和加密相关库
import os
import base64
# 高级加密库，提供AES/RSA等加密算法实现
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization


# AES 加密算法配置（与原 JS 一致：aes-256-cbc）
def encrypt_buf_aes(buf: bytes, aes_key: bytes, aes_iv: bytes) -> bytes:
    """
    AES-256-CBC 加密（对应原 JS 的 encryptBufAes）

    参数说明：
    :param buf: 待加密的原始字节数据
    :param aes_key: 32字节（256位）AES密钥，必须固定长度
    :param aes_iv: 16字节（128位）AES初始化向量，必须固定长度

    返回值：
    :return: 加密后的字节数据（长度为16的整数倍）
    """
    # 创建AES-CBC加密器实例
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(aes_iv), backend=default_backend())
    encryptor = cipher.encryptor()

    # PKCS7 填充（JS crypto 模块默认使用 PKCS7 填充）
    # 填充规则：不足16字节的部分，填充n个0xn字节（n为需要填充的长度）
    pad_len = 16 - (len(buf) % 16)
    padded_buf = buf + bytes([pad_len] * pad_len)

    # 执行加密并返回结果
    return encryptor.update(padded_buf) + encryptor.finalize()


def decrypt_buf_aes(buf: bytes, aes_key: bytes, aes_iv: bytes) -> bytes:
    """
    AES-256-CBC 解密（对应原 JS 的 decryptBufAes）

    参数说明：
    :param buf: 待解密的AES加密字节数据（长度必须为16的整数倍）
    :param aes_key: 32字节（256位）AES密钥
    :param aes_iv: 16字节（128位）AES初始化向量

    返回值：
    :return: 解密后的原始字节数据（已去除PKCS7填充）
    """
    # 创建AES-CBC解密器实例
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(aes_iv), backend=default_backend())
    decryptor = cipher.decryptor()

    # 执行解密（包含填充数据）
    decrypted_padded = decryptor.update(buf) + decryptor.finalize()

    # 去除PKCS7填充：最后一个字节的值即为填充长度
    pad_len = decrypted_padded[-1]
    return decrypted_padded[:-pad_len]


def gen_aes_key_and_iv() -> tuple[bytes, bytes, str]:
    """
    生成AES密钥和向量，并使用RSA公钥加密密钥+向量的组合字符串
    用于客户端与服务器的密钥交换流程

    返回值：
    :return: 元组 (aes_key, aes_iv, rsa_encrypted_str)
             - aes_key: 32字节AES密钥
             - aes_iv: 16字节AES向量
             - rsa_encrypted_str: RSA加密后的密钥+向量十六进制字符串
    """
    # 生成加密安全的随机AES密钥（32字节=256位）
    aes_key = os.urandom(32)
    # 生成加密安全的随机AES向量（16字节=128位）
    aes_iv = os.urandom(16)

    # 拼接密钥和向量的十六进制字符串（便于RSA加密传输）
    origin_str = aes_key.hex() + aes_iv.hex()
    # 截断显示长字符串（日志友好）
    origin_str_display = origin_str if len(origin_str) <= 20 else f"{origin_str[:20]}..."

    # -------------------------- RSA公钥解析 --------------------------
    # XML格式的RSA公钥（从配置/服务端获取）
    from xml.etree import ElementTree as ET
    from base64 import b64decode

    xml_key = """<RSAKeyValue>
<Modulus>
joGdnryXBtzndPYrxJacIfvJPjZUQlVT+HwEz0k9Z8iFKibHqXjGBp7XP+WxJ53hozJYbJDOVX7VV+KXCMczzGSPmwSzc5Pu5ddhvQL8h0BoiLvQXELDKqkdTaVDFewCmguiaIbcedoe2lve1ZYwdAyUif/2xvUJWiMx9/0AuhKuaXobPxvY0KDKWY+jUkTAx/bakQCFr6nG9/3AgyQVWGagTR8wK1kUe9U0QtNbahp/3+4hTYJWrPSU6X9rFHIncxSRXIQtWyCFQuXJtDdwrb7CbbFSXy+2WDA2Rp0YZkkz/4Tb15wip8I/PXNjIQ288iBT7RhnlKlJFqJu9afEQw==
</Modulus>
<Exponent>
AQAB
</Exponent>
</RSAKeyValue>"""

    # 解析XML获取模数(Modulus)和指数(Exponent)
    root = ET.fromstring(xml_key)
    modulus_b64 = root.find('Modulus').text.strip()  # 去除空白字符
    exponent_b64 = root.find('Exponent').text.strip()

    # Base64解码并转换为大整数（RSA公钥核心参数）
    modulus = int.from_bytes(b64decode(modulus_b64), 'big')
    exponent = int.from_bytes(b64decode(exponent_b64), 'big')

    # 构建RSA公钥对象
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
    public_numbers = RSAPublicNumbers(exponent, modulus)
    public_key = public_numbers.public_key(default_backend())

    # -------------------------- RSA加密 --------------------------
    # 使用RSA-PKCS1-OAEP填充方式加密（与JS端保持一致）
    # 哈希算法：SHA1（兼容旧版JS加密逻辑）
    encrypted_bytes = public_key.encrypt(
        origin_str.encode('utf-8'),  # 明文：密钥+向量的十六进制字符串
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA1()),  # 掩码生成函数
            algorithm=hashes.SHA1(),  # 哈希算法
            label=None  # 无标签
        )
    )

    # 转换为十六进制字符串（便于网络传输）
    encrypted_key = encrypted_bytes.hex()
    # 截断显示加密后的字符串
    encrypted_key_display = encrypted_key if len(encrypted_key) <= 20 else f"{encrypted_key[:20]}..."

    # 返回密钥、向量和RSA加密后的字符串（用于密钥交换请求）
    return encrypted_key, aes_key, aes_iv


def deflate_raw_compress(data: bytes) -> bytes:
    """
    DEFLATE原始压缩（无zlib头和CRC校验）
    兼容C#的CompressionHelper.CompressData和JS的zlib.deflateRawSync

    参数说明：
    :param data: 待压缩的原始字节数据

    返回值：
    :return: 纯DEFLATE格式的压缩数据（无zlib头和CRC尾）

    异常处理：
    - 压缩失败时记录错误日志并抛出异常
    """
    try:
        # zlib.compress参数说明：
        # -15：不添加zlib头（原始DEFLATE格式），level=6（默认最优压缩）
        compressed = zlib.compress(data, level=6)

        # 兼容处理：移除可能存在的zlib头（2字节）和CRC校验（4字节）
        # zlib头特征：0x78开头，第二个字节为0x01/0x9c/0xda
        if len(compressed) >= 2 and compressed[0] == 0x78 and (
                compressed[1] == 0x01 or compressed[1] == 0x9c or compressed[1] == 0xda):
            compressed = compressed[2:-4]  # 截取中间的纯DEFLATE数据

        return compressed
    except Exception as e:
        logger.error(f"DEFLATE原始压缩失败：{str(e)}", exc_info=True)
        raise  # 抛出异常，让调用方处理


def deflate_raw_decompress(compressed_data: bytes) -> bytes:
    """
    DEFLATE原始解压（无zlib头和CRC校验）
    兼容C#的CompressionHelper.DecompressData和JS的zlib.inflateRawSync

    参数说明：
    :param compressed_data: 纯DEFLATE格式的压缩数据

    返回值：
    :return: 解压后的原始字节数据

    异常处理：
    - 解压失败时记录错误日志并抛出异常
    """
    try:
        # zlib.decompress参数-15：处理原始DEFLATE数据（无zlib头）
        decompressed = zlib.decompress(compressed_data, -15)
        return decompressed
    except Exception as e:
        logger.error(f"DEFLATE原始解压失败：{str(e)}", exc_info=True)
        raise  # 解压失败抛出异常，避免后续解析错误


def getSendStream(packet_name, json_obj, player_encrypted_dict):
    """
    构建上行数据包（客户端→服务器）
    核心功能：
    1. 根据协议类型选择加密方式（AES/XXTEA）
    2. 打包数据包头部（版本号、命令号、长度、随机数、哈希值）
    3. 拼接加密后的数据包体

    参数说明：
    :param packet_name: 协议名称（如"Common_RsaExchangeKeyReq"）
    :param json_obj: 协议内容（JSON对象）
    :param player_encrypted_dict: 玩家加密信息字典，包含aes_key/aes_iv等

    返回值：
    :return: 元组 (完整数据包字节流, Packet对象)
    """
    # 1. 创建Packet对象并获取原始数据包体
    packet = Packet.Packet(packet_name, json_obj)
    buf = b''  # 最终返回的数据包字节流
    packet_buf = packet.getdatastream()  # 获取协议原始字节数据

    # 2. 选择加密方式和版本号
    # 特殊协议：密钥交换请求强制使用XXTEA+版本2
    if packet_name == "Common_RsaExchangeKeyReq":
        encrypted_data = xxtea.encrypt(packet_buf, Packet.encrypt_key_client)
        version = 2  # XXTEA加密对应版本2
        encrypt_method = "XXTEA"
        compress_flag = 0  # 上行数据暂不压缩
    else:
        # 普通协议：优先使用AES加密（版本6），备用XXTEA（版本2）
        aes_key = player_encrypted_dict.get('aes_key', b'')
        aes_iv = player_encrypted_dict.get('aes_iv', b'')

        if aes_key and aes_iv:
            # AES-256-CBC加密（版本6）
            encrypted_data = encrypt_buf_aes(packet_buf, aes_key, aes_iv)
            version = 6  # AES加密对应版本6
            encrypt_method = "AES-256-CBC"
            compress_flag = 0  # 上行数据暂不压缩
        else:
            # 降级使用XXTEA加密（版本2）
            encrypted_data = xxtea.encrypt(packet_buf, Packet.encrypt_key_client)
            version = 2
            encrypt_method = "XXTEA"
            compress_flag = 0  # 上行数据暂不压缩

    # 3. 生成数据包校验相关数据
    randVal = random.randint(10000000, 99999999)  # 8位随机数（防重放/校验）
    # 计算原始数据包体的XXHash32哈希值（种子固定）
    hash_value = xxhash.xxh32(packet_buf, seed=Packet.seed_key_cliet).intdigest()
    # 哈希值拆分（高位+低位），用于二次哈希计算
    high = hash_value >> 16
    low = hash_value & 0xFFFF
    hash1_val = high * 65536 + low

    # 4. 构建数据包头部
    buf += b'\x6e\x7a'  # 数据包魔数（固定标识，用于校验数据包合法性）
    # 打包基础头部：版本号(2字节) + 命令号(4字节) + 数据长度(4字节) + 随机数(4字节)
    buf += struct.pack('>H3I', version, packet.getid(), len(encrypted_data), randVal)

    # 5. 计算头部哈希值（防篡改）
    hash_value2 = xxhash.xxh32(buf, seed=hash1_val).intdigest()
    high2 = hash_value2 >> 16
    low2 = hash_value2 & 0xFFFF
    hash2_val = high2 * 65536 + low2

    # 6. 拼接哈希值和加密数据体
    buf += struct.pack('>I', hash2_val)  # 头部哈希值（4字节）
    buf += encrypted_data  # 加密后的数据包体

    # 返回完整数据包和Packet对象
    return buf, packet


def getpackets_s2c(buf, player_encrypted_dict):
    """
    解析下行数据包（服务器→客户端）
    核心功能：
    1. 校验数据包合法性（魔数）
    2. 循环解析多个数据包（支持粘包处理）
    3. 根据版本号选择解密方式（AES/XXTEA）
    4. 处理压缩数据（DEFLATE解压）
    5. 解析数据包内容并返回

    参数说明：
    :param buf: 原始下行字节数据流（可能包含多个数据包）
    :param player_encrypted_dict: 玩家加密信息字典，包含aes_key/aes_iv等

    返回值：
    :return: 元组 (解析后的Packet列表, 未处理完的剩余字节数据)
    """
    packetlist = []  # 存储解析成功的Packet对象

    # 1. 校验数据包魔数（合法性检查）
    if buf[:2] != b'\x6e\x7a':
        return ([], b'')  # 非法数据包，返回空列表和原始数据

    # 2. 循环解析数据包（处理粘包）
    # 每个数据包最小长度：魔数(2) + 头部(20) = 22字节（此处按20字节头部处理）
    while len(buf) >= 20:
        # 解析数据包头部（格式：>H4I → 2字节版本 + 4*4字节整数）
        # 字段说明：version(版本), cmd_id(命令号), data_body_len(数据体长度), randVal(随机数), compress_flag(压缩标志)
        (version, cmd_id, data_body_len, randVal, compress_flag) = struct.unpack('>H4I', buf[2:20])

        # 计算单个数据包总长度：头部(20) + 数据体长度
        total_packet_len = 20 + data_body_len

        # 数据不完整：剩余数据不足，退出循环（等待后续数据）
        if len(buf) < total_packet_len:
            break

        # 3. 提取加密数据体并解密
        encrypted_body = buf[20:20 + data_body_len]  # 加密的数据体
        decrypted_body = b''  # 解密后的原始数据体

        try:
            # 版本8：AES-256-CBC解密（需验证密钥有效性）
            if version == 8 and player_encrypted_dict.get('aes_key', '') and player_encrypted_dict.get('aes_iv', ''):
                aes_key = player_encrypted_dict['aes_key']
                aes_iv = player_encrypted_dict['aes_iv']
                decrypted_body = decrypt_buf_aes(encrypted_body, aes_key, aes_iv)
            else:
                # 其他版本：XXTEA解密（备用加密方式）
                decrypted_body = xxtea.decrypt(encrypted_body, Packet.encrypt_key)

            # 4. 处理压缩数据（压缩标志=1时解压）
            if compress_flag == 1:
                decrypted_body = deflate_raw_decompress(decrypted_body)

        except Exception as e:
            # 解密/解压失败：记录错误并跳过当前数据包
            logger.error(
                f"[接收消息-下行] 命令号{cmd_id} | 版本号: {version} | 解密/解压失败：{str(e)}",
                exc_info=True
            )
            buf = buf[total_packet_len:]  # 跳过当前数据包
            continue

        # 5. 解析数据包内容
        try:
            # 根据命令号获取协议名称（未知命令号显示"未知命令_XXX"）
            packet_name = Packet.Defines.ID_DEFINE.get(cmd_id, f"未知命令_{cmd_id}")
            packet = Packet.Packet(packet_name)  # 创建Packet对象
            packet.filldatafromstream(decrypted_body)  # 填充解密后的数据
            packet.buf_length = total_packet_len  # 记录数据包总长度
            packetlist.append(packet)  # 添加到解析列表

        except Exception as e:
            # 解析失败：记录错误但不中断后续解析
            logger.error(
                f"[接收消息-下行] 命令号{cmd_id} | 版本号: {version} | 协议解析失败：{str(e)}",
                exc_info=True
            )

        # 6. 移动缓冲区指针，处理下一个数据包
        buf = buf[total_packet_len:]

    # 返回解析结果和剩余未处理数据（用于粘包处理）
    return (packetlist, buf)


def heartbeatCoroutine(player):
    """
    大厅心跳协程（维持客户端与大厅服务器的连接）

    参数说明：
    :param player: 玩家对象，包含连接状态、UID等信息

    功能说明：
    - 每2秒发送一次心跳包（Common_HeartBeatReq）
    - 通过player["heartbeat_on"]控制协程启停
    """
    player["heartbeat_on"] = True  # 心跳开关（True=运行，False=停止）
    while player["heartbeat_on"]:
        # 发送心跳请求（beat字段填充玩家UID）
        player.sendPacket("Common_HeartBeatReq", {"beat": player["uid"]})
        gevent.sleep(2)  # 协程休眠2秒（非阻塞等待）


def heartbeatGameCoroutine(player):
    """
    游戏心跳协程（维持客户端与游戏服务器的连接）

    参数说明：
    :param player: 玩家对象，包含连接状态、UID等信息

    功能说明：
    - 每2秒发送一次游戏心跳包（Common_GameHeartBeatReq）
    - 通过player["heartbeat_game_on"]控制协程启停
    """
    player["heartbeat_game_on"] = True  # 游戏心跳开关
    while player["heartbeat_game_on"]:
        # 发送游戏心跳请求
        player.sendPacket("Common_GameHeartBeatReq", {"beat": player["uid"]})
        gevent.sleep(2)  # 2秒心跳间隔


def recHallCoroutine(player):
    """
    大厅数据接收协程（异步接收并处理大厅服务器消息）

    参数说明：
    :param player: 玩家对象，包含连接状态、消息处理方法等

    功能说明：
    - 循环接收大厅服务器数据包
    - 调用handleResponse处理解析后的数据包
    - 通过player["receive_hall_on"]控制协程启停
    """
    player["receive_hall_on"] = True  # 大厅接收开关
    while player["receive_hall_on"]:
        # 接收大厅数据包
        packetlist = player.recvPacket(type="hall")
        # 处理接收到的数据包（记录处理时间）
        player.handleResponse(packetlist, "hall", time.perf_counter())


def recGameCoroutine(player):
    """
    游戏数据接收协程（异步接收并处理游戏服务器消息）

    参数说明：
    :param player: 玩家对象，包含连接状态、消息处理方法等

    功能说明：
    - 循环接收游戏服务器数据包
    - 调用handleResponse处理解析后的数据包
    - 通过player["receive_game_on"]控制协程启停
    """
    player["receive_game_on"] = True  # 游戏接收开关
    while player["receive_game_on"]:
        # 接收游戏数据包
        packetlist = player.recvPacket(type="game")
        # 处理接收到的数据包
        player.handleResponse(packetlist, "game", time.perf_counter())


def recConfigServerCoroutine(player):
    """
    配置服务器数据接收协程（异步接收并处理配置服务器消息）

    参数说明：
    :param player: 玩家对象，包含连接状态、消息处理方法等

    功能说明：
    - 循环接收配置服务器数据包
    - 调用handleResponse处理解析后的数据包
    - 通过player["receive_config_server_on"]控制协程启停
    """
    player["receive_config_server_on"] = True  # 配置服务器接收开关
    while player["receive_config_server_on"]:
        # 接收配置服务器数据包
        packetlist = player.recvPacket(type="config_server")
        # 处理接收到的数据包
        player.handleResponse(packetlist, "config_server", time.perf_counter())