# -*- coding: utf-8 -*-
"""
数据包接收与解析模块
功能：
1. 接收大厅/游戏服务器的网络数据（支持TCP Socket和WebSocket）
2. 处理粘包问题（通过输入缓冲区拼接数据）
3. 调用工具类解析数据包（解密、解压、协议解析）
4. 处理网络异常（断连、Socket错误），自动关闭无效连接
5. 控制日志输出（过滤心跳包，非压测模式输出详细日志）
"""
from gevent import socket  # Gevent非阻塞Socket（支持协程）
from . import utils  # 导入工具模块（数据包解包、解密等）
import json  # JSON数据处理
import time  # 时间相关操作
from .reqResDic import REQ_TO_RES  # 请求-响应协议映射表（此处未直接使用，保留导入）


class recvPacket():
    """
    数据包接收与解析类
    核心特性：
    - 支持区分大厅(hall)/游戏(game)两种服务器类型
    - 兼容TCP Socket和WebSocket两种通信方式
    - 处理粘包：通过输入缓冲区拼接不完整数据，等待后续数据补充
    - 异常处理：断连/Socket错误时自动关闭连接并抛出异常
    - 日志过滤：非压测模式下仅输出非心跳包的解析日志
    """

    def __init__(self, player):
        """
        初始化方法

        参数说明：
        :param player: 玩家对象，包含核心属性：
                       - hall_socket/game_socket: 对应服务器的网络连接（Socket/WebSocket）
                       - hall_inputbuf/game_inputbuf: 输入缓冲区（处理粘包）
                       - hall_rsa_encrypted/game_rsa_encrypted: 对应服务器的加密信息（解密用）
                       - using_websocket: 是否使用WebSocket通信（True/False）
                       - loadtest(): 是否为压测模式（返回True/False）
                       - log(): 日志输出方法
                       - quit_game(): 退出游戏的清理方法（游戏服务器断连时调用）
        """
        self.player = player  # 保存玩家对象引用

    def run(self, type="hall"):
        """
        核心执行方法：接收并解析指定服务器的数据包

        参数说明：
        :param type: 服务器类型，可选值：
                     - "hall"：大厅服务器（默认值）
                     - "game"：游戏服务器

        返回值：
        :return: list[Packet] - 解析成功的Packet对象列表（空列表表示无有效数据包）

        异常抛出：
        - 连接被服务器关闭时：抛出断连异常
        - Socket错误时：抛出Socket异常
        """
        packetlist = []  # 存储解析成功的Packet对象

        # 1. 处理大厅服务器数据接收
        if type == "hall":
            # 安全检查：大厅Socket未连接则直接返回空列表
            if self.player["hall_socket"] is not None:
                try:
                    # 根据通信方式接收数据：
                    # - TCP Socket：接收最大65536字节（常规MTU上限）
                    # - WebSocket：调用专属recv方法
                    if not self.player['using_websocket']:
                        buf = self.player["hall_socket"].recv(65536)
                    else:
                        buf = self.player["hall_socket"].recv()

                    # 数据为空 → 服务器主动关闭连接
                    if not buf:
                        # 关闭无效连接并清空引用
                        self.player["hall_socket"].close()
                        self.player["hall_socket"] = None
                        raise Exception("connection closed by hall server!")  # 抛出断连异常
                    else:
                        # 拼接缓冲区数据（处理粘包：上次未解析完的数据 + 新接收的数据）
                        buf = self.player["hall_inputbuf"] + buf
                        # 调用工具类解析数据包：返回解析结果和剩余未处理数据
                        # 传入大厅加密信息，用于AES/XXTEA解密
                        packetlist, self.player["hall_inputbuf"] = utils.getpackets_s2c(buf, self.player[
                            'hall_rsa_encrypted'])

                # 捕获Socket异常（如连接超时、重置等）
                except socket.error as e:
                    # 清理无效连接
                    self.player["hall_socket"].close()
                    self.player["hall_socket"] = None
                    raise Exception(f"hall server socket error: {e}")  # 抛出Socket异常

        # 2. 处理游戏服务器数据接收
        else:
            # 安全检查：游戏Socket未连接则直接返回空列表
            if self.player["game_socket"] is not None:
                try:
                    # 根据通信方式接收数据
                    if not self.player['using_websocket']:
                        buf = self.player["game_socket"].recv(65536)
                    else:
                        buf = self.player["game_socket"].recv()

                    # 数据为空 → 服务器主动关闭连接
                    if not buf:
                        # 关闭无效连接并清空引用
                        self.player["game_socket"].close()
                        self.player["game_socket"] = None
                        self.player.quit_game()  # 调用游戏退出清理方法
                        raise Exception("connection closed by game server!")  # 抛出断连异常
                    else:
                        # 拼接缓冲区数据（处理粘包）
                        buf = self.player["game_inputbuf"] + buf
                        # 调用工具类解析数据包（传入游戏加密信息）
                        packetlist, self.player["game_inputbuf"] = utils.getpackets_s2c(buf, self.player[
                            'game_rsa_encrypted'])

                # 捕获Socket异常
                except socket.error as e:
                    # 清理无效连接
                    self.player["game_socket"].close()
                    self.player["game_socket"] = None
                    raise Exception(f"game server socket error: {e}")  # 抛出Socket异常

        # 3. 日志输出控制
        # 非压测模式下输出解析日志，过滤心跳包（避免日志冗余）
        if not self.player.loadtest():
            # 遍历解析成功的数据包
            for packet in packetlist:
                # 过滤的心跳包协议列表
                skip_log_packets = [
                    "Common_HeartBeatReq",  # 大厅心跳请求
                    "Common_GameHeartBeatReq",  # 游戏心跳请求
                    "Common_HeartBeatRes",  # 大厅心跳响应
                    "Common_GameHeartBeatRes"  # 游戏心跳响应
                ]
                # 仅输出非心跳包的日志
                if packet.getname() not in skip_log_packets:
                    self.player.log(
                        'recvPacket: %s \n %s \n' % (
                            packet.getname(),  # 协议名称
                            packet.getjsonstring()  # 协议JSON内容
                        )
                    )

        # 返回解析成功的Packet列表
        return packetlist