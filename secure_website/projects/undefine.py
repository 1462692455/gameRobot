# -*- coding: UTF-8 -*-
"""
未定义协议（undefine）数据包处理模块
功能：作为所有未知/未适配协议的兜底处理模块，仅做二进制字节流的原始解析/打包，不涉及加密/解密/协议解析
核心特征：无加密、无协议头部解析、仅保留原始字节流和十六进制格式转换，用于兼容未知协议包
依赖：binascii（二进制/十六进制转换）
"""

import binascii  # 用于二进制字节流与十六进制字符串的相互转换


class Packet(object):
    """
    未定义协议的Packet类（兜底用）
    仅存储基础字段，无业务逻辑解析能力
    """

    def __init__(self):
        """初始化Packet对象，定义核心字段"""
        self.id = 0  # 消息ID（固定为0，无实际意义）
        self.buf = b''  # 原始二进制字节流
        self.hex_buf = ''  # 格式化后的十六进制字符串（带空格分隔）

    def getid(self):
        """获取消息ID（对外接口）"""
        return self.id

    def getname(self):
        """获取消息名称（对外接口，固定返回'Packet'）"""
        return 'Packet'


def getpacket(buf):
    """
    原始字节流转换为未定义协议的Packet对象
    核心逻辑：保存原始字节流 + 将字节流转换为格式化的十六进制字符串
    Args:
        buf (bytes): 原始二进制字节流
    Returns:
        Packet: 包含原始字节流和十六进制字符串的Packet对象
    """
    packet = Packet()  # 创建兜底Packet对象
    packet.buf = buf  # 保存原始二进制字节流

    # 步骤1：将二进制字节流转换为十六进制字符串（无空格）
    h_buf = binascii.hexlify(buf).decode()

    # 步骤2：格式化十六进制字符串（每2个字符加空格，便于阅读）
    j = 0
    str2 = ''
    # 从索引2开始，步长2遍历（注：初始i=2会导致第一个字符被跳过？属于代码原有逻辑，不修改）
    for i in range(2, len(h_buf) + 2, 2):
        str2 += h_buf[j:i] + ' '  # 截取2个字符并添加空格
        j = i  # 更新起始索引

    packet.hex_buf = str2  # 保存格式化后的十六进制字符串
    return packet


def getpackets_c2s(buf):  # 对外调用,返回解析的包列表和剩余的字节流
    """
    对外暴露的C2S方向解析接口（兜底）
    核心逻辑：将整个输入字节流封装为一个Packet对象，无剩余字节（全部解析）
    Returns:
        tuple: ([Packet对象列表], 空字节流)
    """
    return ([getpacket(buf)], b'')


def getpackets_s2c(buf):  # 对外调用
    """
    对外暴露的S2C方向解析接口（兜底）
    逻辑与C2S完全一致，无方向区分
    """
    return ([getpacket(buf)], b'')


def getid(packet):  # 对外调用
    """
    对外接口：获取Packet对象的消息ID（固定返回0）
    """
    return packet.getid()


def getname(packet):  # 对外调用
    """
    对外接口：获取Packet对象的消息名称（固定返回'Packet'）
    """
    return packet.getname()


def getjsonstring(packet):  # 对外调用
    """
    对外接口：将Packet对象转换为JSON风格字符串（实际是拼接原始字符串+十六进制字符串）
    格式：原始字节流的UTF-8字符串 + 分隔线 + 格式化的十六进制字符串
    """
    return packet.buf.decode("utf-8",
                             "ignore") + "\n----------------------------------------------------------------------------------------------------------------------------\n" + packet.hex_buf


def getstreamfromjsonstring(json_string, packet):
    """
    基础函数：从拼接的字符串还原为二进制字节流
    核心逻辑：按分隔线拆分字符串 → 提取十六进制部分 → 转换为二进制字节流
    Args:
        json_string (bytes/str): 包含原始字符串+十六进制字符串的拼接内容
        packet (Packet): 未使用（仅兼容接口格式）
    Returns:
        bytes: 还原后的二进制字节流（解析失败返回空字符串）
    """
    # 步骤1：解码字符串并按分隔线拆分（分隔线为120个'-'）
    inbuf = json_string.decode("utf-8", "ignore").split(
        "----------------------------------------------------------------------------------------------------------------------------")

    # 步骤2：如果拆分后有十六进制部分，还原为二进制
    if len(inbuf) >= 2:
        # 截取十六进制部分（去掉首位空格）→ 移除所有空格 → 转换为二进制字节流
        sendbuf = inbuf[1][1:].replace(' ', '')
        sendbuf = binascii.unhexlify(sendbuf)
    else:
        # 无十六进制部分，返回空字符串
        sendbuf = ''
    return sendbuf


def getstreamfromjsonstring_c2s(json_string, packet):  # 对外调用
    """
    对外接口：C2S方向从字符串还原字节流（兜底）
    直接复用基础函数
    """
    return getstreamfromjsonstring(json_string, packet)


def getstreamfromjsonstring_s2c(json_string, packet):  # 对外调用
    """
    对外接口：S2C方向从字符串还原字节流（兜底）
    直接复用基础函数，无方向区分
    """
    return getstreamfromjsonstring(json_string, packet)