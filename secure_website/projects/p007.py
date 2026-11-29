# -*- coding: UTF-8 -*-
"""
P007协议网络数据包编解码核心模块
功能：实现P007自定义协议数据包的解析、加密、解密、序列化、反序列化
与BYDK协议差异：头部长度更长(24字节)、新增seqId/protoErrCode字段、双版本密钥、随机值范围不同
依赖：struct(字节打包)、xxtea(加密)、xxhash(哈希校验)、random(生成随机数)
"""
import struct  # 用于C风格字节流的打包/解包
import xxtea  # XXTEA对称加密算法，用于数据包加密（区分客户端/服务器密钥）
import xxhash  # XX哈希算法，用于数据包校验（区分客户端/服务器种子）
import random  # 生成随机数，用于数据包随机值填充（范围比BYDK更大）

# 导入P007协议专属的数据包处理类（对应p007_netpackets目录）
from .p007_netpackets import Packet


def getpackets(buf):
    """
    P007协议基础数据包解析函数（通用C2S/S2C方向）
    核心逻辑：校验魔数 → 解包24字节头部 → 按版本选密钥解密 → 按错误码创建Packet对象 → 填充字段
    Args:
        buf (bytes): 原始二进制数据包字节流
    Returns:
        tuple: (解析后的Packet对象列表, 剩余未解析的字节流)
    Raises:
        TypeError: 数据包头部魔数不匹配（非P007协议包）
    """
    packetlist = []  # 存储解析后的Packet对象
    # 校验数据包头部魔数（与BYDK一致：0x6e7a = b'\x6e\x7a'），确认是P007协议包
    if buf[:2] != b'\x6e\x7a':
        raise TypeError("Not 007 packet type!")
    # 循环解析：每次解析一个完整包，剩余字节需≥24字节（P007头部长度，比BYDK多4字节）
    while len(buf) >= 24:
        # 解包头部2-24字节（共22字节）：>表示大端序
        # 头部结构：
        # version(版本,2字节)、id(消息ID,4字节)、size(数据体长度,4字节)、randVal(随机值,4字节)
        # seqId(序列号,2字节)、protoErrCode(协议错误码,2字节)、srcHash(哈希值,4字节)
        (version, id, size, randVal, seqId, protoErrCode, srcHash) = struct.unpack('>H3I2HI', buf[2:24])

        # 检查剩余字节是否足够包含完整数据体（头部24字节 + 数据体size字节）
        if len(buf) >= (24 + size):
            # 按版本选择解密密钥：版本1用通用密钥，其他版本用客户端专属密钥
            if version == 1:
                decrypted_data = xxtea.decrypt(buf[24:24 + size], Packet.encrypt_key)
            else:
                decrypted_data = xxtea.decrypt(buf[24:24 + size], Packet.encrypt_key_client)

                # 按协议错误码创建Packet对象：
            # - 错误码>0：固定创建ID=10007的错误包
            # - 错误码=0：按消息ID创建对应业务包
            if protoErrCode > 0:
                packet = Packet.Packet(Packet.Defines.ID_DEFINE[10007])
            else:
                packet = Packet.Packet(Packet.Defines.ID_DEFINE[id])

            # 从解密后的字节流填充Packet对象的业务字段（反序列化）
            packet.filldatafromstream(decrypted_data)
            # 为Packet对象补充头部的扩展字段（P007特有）
            packet.seqId = seqId  # 序列号：用于包的顺序校验
            packet.protoErrCode = protoErrCode  # 协议错误码：0=正常，>0=异常

            packetlist.append(packet)  # 将解析后的包加入列表
            buf = buf[24 + size:]  # 截取剩余未解析的字节流
        else:
            break  # 字节不足，退出解析循环
    return (packetlist, buf)


def getpackets_c2s(buf):  # 对外调用,返回解析的包列表和剩余的字节流
    """
    对外暴露的C2S（客户端→服务器）数据包解析接口
    P007协议C2S/S2C解析逻辑一致，直接复用基础解析函数getpackets
    """
    return getpackets(buf)


def getpackets_s2c(buf):  # 对外调用
    """
    对外暴露的S2C（服务器→客户端）数据包解析接口
    P007协议C2S/S2C解析逻辑一致，直接复用基础解析函数getpackets
    """
    return getpackets(buf)


def getid(packet):  # 对外调用
    """
    对外接口：获取Packet对象的消息ID
    Args:
        packet (Packet): 解析后的P007协议Packet对象
    Returns:
        int: 消息ID（如错误包的10007）
    """
    return packet.getid()


def getname(packet):  # 对外调用
    """
    对外接口：获取Packet对象的消息名称
    Args:
        packet (Packet): 解析后的P007协议Packet对象
    Returns:
        str: 消息名称（如错误包对应的名称）
    """
    return packet.getname()


def getjsonstring(packet):  # 对外调用
    """
    对外接口：将Packet对象转换为JSON字符串
    Args:
        packet (Packet): 解析后的P007协议Packet对象
    Returns:
        str: JSON格式的数据包内容
    """
    return packet.getjsonstring()


def getstreamfromjsonstring(json_string, packet):
    """
    基础函数：从JSON字符串生成P007协议二进制数据包（S2C方向默认调用）
    核心逻辑：JSON→字节流→加密→组装24字节头部→计算哈希→拼接数据体
    Args:
        json_string (bytes/str): JSON格式的数据包内容（字节流需解码）
        packet (Packet): 待序列化的P007协议Packet对象
    Returns:
        bytes: 完整的P007协议二进制数据包
    """
    buf = b''
    # 将JSON字符串转换为协议字节流（忽略解码错误）
    packet_buf = packet.getstreamfromjsonstring(json_string.decode("utf-8", "ignore"))
    # 使用通用密钥加密业务字节流
    encrypted_data = xxtea.encrypt(packet_buf, Packet.encrypt_key)
    # 生成随机值（范围：10000000-99999999，比BYDK的0-9999999更大）
    randVal = random.randint(10000000, 99999999)

    # 第一步哈希计算：基于业务字节流和通用种子
    hash_value = xxhash.xxh32(packet_buf, seed=Packet.seed_key).intdigest()
    high = hash_value >> 16  # 取哈希值高16位
    low = hash_value & 0xFFFF  # 取哈希值低16位
    hash1_val = high * 65536 + low  # 重组哈希值

    # 组装数据包头部：
    buf += b'\x6e\x7a'  # 添加魔数
    # 打包头部2-22字节：版本1 + 消息ID + 加密数据长度 + 随机值 + 序列号 + 错误码
    buf += struct.pack('>H3I2H', 1, packet.getid(), len(encrypted_data), randVal, packet.seqId, packet.protoErrCode)

    # 第二步哈希计算：基于已组装的头部和第一步哈希值
    hash_value2 = xxhash.xxh32(buf, seed=hash1_val).intdigest()
    high = hash_value2 >> 16
    low = hash_value2 & 0xFFFF
    hash2_val = high * 65536 + low

    buf += struct.pack('>I', hash2_val)  # 添加第二步哈希值（头部最后4字节）
    buf += encrypted_data  # 添加加密后的业务数据体
    return buf


def getstreamfromjsonstring_c2s(json_string, packet):  # 对外调用
    """
    对外接口：从JSON字符串生成C2S（客户端→服务器）方向P007协议包
    与S2C差异：使用客户端密钥/种子、版本号为2
    """
    buf = b''
    packet_buf = packet.getstreamfromjsonstring(json_string.decode("utf-8", "ignore"))
    # 使用客户端专属密钥加密
    encrypted_data = xxtea.encrypt(packet_buf, Packet.encrypt_key_client)
    randVal = random.randint(10000000, 99999999)
    # 使用客户端专属种子计算哈希（注：代码中seed_key_cliet疑似笔误，应为seed_key_client）
    hash_value = xxhash.xxh32(packet_buf, seed=Packet.seed_key_cliet).intdigest()
    high = hash_value >> 16
    low = hash_value & 0xFFFF
    hash1_val = high * 65536 + low
    buf += b'\x6e\x7a'
    # 版本号为2（区别于S2C的1）
    buf += struct.pack('>H3I2H', 2, packet.getid(), len(encrypted_data), randVal, packet.seqId, packet.protoErrCode)
    hash_value2 = xxhash.xxh32(buf, seed=hash1_val).intdigest()
    high = hash_value2 >> 16
    low = hash_value2 & 0xFFFF
    hash2_val = high * 65536 + low
    buf += struct.pack('>I', hash2_val)
    buf += encrypted_data
    return buf


def getstreamfromjsonstring_s2c(json_string, packet):  # 对外调用
    """
    对外接口：从JSON字符串生成S2C（服务器→客户端）方向P007协议包
    直接复用基础函数getstreamfromjsonstring
    """
    return getstreamfromjsonstring(json_string, packet)


def getstream_c2s(packet):  # 对外调用
    """
    对外接口：从Packet对象生成C2S方向二进制数据包（无需JSON中转）
    逻辑与getstreamfromjsonstring_c2s一致，仅字节流来源不同（直接从Packet取）
    """
    buf = b''
    # 直接从Packet对象获取业务字节流（无需JSON转换）
    packet_buf = packet.getdatastream()
    encrypted_data = xxtea.encrypt(packet_buf, Packet.encrypt_key_client)
    randVal = random.randint(10000000, 99999999)
    hash_value = xxhash.xxh32(packet_buf, seed=Packet.seed_key_cliet).intdigest()
    high = hash_value >> 16
    low = hash_value & 0xFFFF
    hash1_val = high * 65536 + low
    buf += b'\x6e\x7a'
    buf += struct.pack('>H3I2H', 2, packet.getid(), len(encrypted_data), randVal, packet.seqId, packet.protoErrCode)
    hash_value2 = xxhash.xxh32(buf, seed=hash1_val).intdigest()
    high = hash_value2 >> 16
    low = hash_value2 & 0xFFFF
    hash2_val = high * 65536 + low
    buf += struct.pack('>I', hash2_val)
    buf += encrypted_data
    return buf


def getstream_s2c(packet):  # 对外调用
    """
    对外接口：从Packet对象生成S2C方向二进制数据包（无需JSON中转）
    逻辑与getstreamfromjsonstring一致，仅字节流来源不同
    """
    buf = b''
    packet_buf = packet.getdatastream()
    encrypted_data = xxtea.encrypt(packet_buf, Packet.encrypt_key)
    randVal = random.randint(10000000, 99999999)
    hash_value = xxhash.xxh32(packet_buf, seed=Packet.seed_key).intdigest()
    high = hash_value >> 16
    low = hash_value & 0xFFFF
    hash1_val = high * 65536 + low
    buf += b'\x6e\x7a'
    buf += struct.pack('>H3I2H', 1, packet.getid(), len(encrypted_data), randVal, packet.seqId, packet.protoErrCode)
    hash_value2 = xxhash.xxh32(buf, seed=hash1_val).intdigest()
    high = hash_value2 >> 16
    low = hash_value2 & 0xFFFF
    hash2_val = high * 65536 + low
    buf += struct.pack('>I', hash2_val)
    buf += encrypted_data
    return buf