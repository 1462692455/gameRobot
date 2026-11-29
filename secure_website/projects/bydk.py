# -*- coding: UTF-8 -*-
"""
比亚迪(BYDK)网络数据包编解码核心模块
功能：实现BYDK自定义协议数据包的解析、加密、解密、序列化、反序列化
依赖：struct(字节打包)、xxtea(加密)、xxhash(哈希校验)、zlib(压缩)、binascii(进制转换)
"""
import struct       # 用于C风格字节流的打包/解包
import xxtea        # XXTEA对称加密算法，用于数据包加密
import xxhash       # XX哈希算法，用于数据包校验
import random       # 生成随机数，用于数据包随机值填充
import binascii     # 二进制/ASCII转换（当前代码未直接使用，保留依赖）
import zlib         # 用于数据包压缩/解压缩（S2C方向包）

# 导入自定义的数据包处理类（对应projects/bydk_netpackets目录）
from .bydk_netpackets import Packet

def getpackets(buf):
    """
    基础数据包解析函数（C2S方向，客户端→服务器）
    核心逻辑：校验包标识 → 解包头部 → 解密数据 → 解析为Packet对象
    Args:
        buf (bytes): 原始二进制数据包字节流
    Returns:
        tuple: (解析后的Packet对象列表, 剩余未解析的字节流)
    Raises:
        TypeError: 数据包头部标识不匹配（非BYDK协议包）
    """
    packetlist = []  # 存储解析后的Packet对象
    # 校验数据包头部魔数（0x6e7a = b'\x6e\x7a'），确认是BYDK协议包
    if buf[:2] != b'\x6e\x7a':
        raise TypeError("Not bydk packet type!")
    # 循环解析：每次解析一个完整包，直到剩余字节不足一个包的最小长度（20字节头部）
    while len(buf) >= 20:
        # 解包头部2-20字节（共18字节）：>表示大端序，H=2字节无符号短整型，I=4字节无符号整型
        # 头部结构：version(版本,2字节)、id(消息ID,4字节)、size(数据体长度,4字节)、randVal(随机值,4字节)、srcHash(哈希值,4字节)
        (version, id, size, randVal, srcHash) = struct.unpack('>H4I',buf[2:20])
        # 检查剩余字节是否足够包含完整数据体（头部20字节 + 数据体size字节）
        if len(buf) >= (20 + size):
            # XXTEA解密数据体（使用Packet类中定义的加密密钥）
            decrypted_data = xxtea.decrypt(buf[20:20+size], Packet.encrypt_key)
            # 根据消息ID创建对应的Packet对象（ID_DEFINE是消息ID→名称的映射）
            packet = Packet.Packet(Packet.Defines.ID_DEFINE[id])
            packet.proto_bytes = decrypted_data  #保存proto字节流，以后删除（临时调试字段）
            # 从解密后的字节流填充Packet对象的字段（反序列化）
            packet.filldatafromstream(decrypted_data)
            packetlist.append(packet)  # 将解析后的包加入列表
            buf = buf[20+size:]        # 截取剩余未解析的字节流
        else:
            break  # 字节不足，退出解析循环
    return (packetlist,buf)

def getpackets_c2s(buf):    #对外调用,返回解析的包列表和剩余的字节流
    """
    对外暴露的C2S（客户端→服务器）数据包解析接口
    直接复用基础解析函数getpackets
    """
    return getpackets(buf)

def getpackets_s2c(buf):    #对外调用
    """
    S2C（服务器→客户端）数据包解析函数
    与C2S的差异：头部最后一个字段是iszip（压缩标识），支持数据解压缩
    Args:
        buf (bytes): 原始二进制数据包字节流
    Returns:
        tuple: (解析后的Packet对象列表, 剩余未解析的字节流)
    Raises:
        TypeError: 数据包头部标识不匹配（非BYDK协议包）
    """
    packetlist = []
    # 校验数据包头部魔数
    if buf[:2] != b'\x6e\x7a':
        raise TypeError("Not bydk packet type!")
    while len(buf) >= 20:
        # 解包头部：最后一个字段是iszip（压缩标识，4字节），替代C2S的srcHash
        (version, id, size, randVal, iszip) = struct.unpack('>H4I',buf[2:20])
        if len(buf) >= (20 + size):
            # 解密数据体
            decrypted_data = xxtea.decrypt(buf[20:20+size], Packet.encrypt_key)
            # 创建对应Packet对象
            packet = Packet.Packet(Packet.Defines.ID_DEFINE[id])
            # 如果压缩标识为1，对解密后的数据进行解压缩
            if iszip == 1:
                decrypted_data = zlib.decompress(decrypted_data)
            packet.proto_bytes = decrypted_data  #保存proto字节流，以后删除（临时调试字段）
            packet.filldatafromstream(decrypted_data)  # 填充Packet字段
            packetlist.append(packet)
            buf = buf[20+size:]
        else:
            break
    return (packetlist,buf)

def getid(packet):    #对外调用
    """
    对外接口：获取Packet对象的消息ID
    Args:
        packet (Packet): 解析后的Packet对象
    Returns:
        int: 消息ID（如心跳包的10002）
    """
    return packet.getid()

def getname(packet):    #对外调用
    """
    对外接口：获取Packet对象的消息名称
    Args:
        packet (Packet): 解析后的Packet对象
    Returns:
        str: 消息名称（如"Common_HeartBeatReq"）
    """
    return packet