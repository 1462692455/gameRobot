# -*- coding: utf-8 -*-
"""
数据包发送模块
功能：
1. 封装通用的数据包发送逻辑，自动区分大厅(Hall)/游戏(Game)服务器
2. 支持压测模式（Locust）的请求事件上报
3. 控制日志输出（过滤心跳包，非压测模式才输出详细日志）
4. 根据REQ_TO_RES映射表区分需要/不需要等待响应的数据包
"""
from . import utils  # 导入工具模块（数据包打包、加密等）
import json  # JSON数据格式化
import time  # 时间戳/耗时计算
from .reqResDic import REQ_TO_RES  # 请求-响应协议映射表（标记需要等待响应的协议）


class sendPacket():
    """
    数据包发送类
    核心特性：
    - 自动识别协议归属（大厅/游戏服务器）
    - 区分需要记录的协议（REQ_TO_RES内）和普通协议
    - 压测模式下上报Locust请求事件，非压测模式输出详细日志
    - 过滤心跳包日志，避免日志冗余
    """

    def __init__(self, player):
        """
        初始化方法

        参数说明：
        :param player: 玩家对象，包含核心属性：
                       - hall_rsa_encrypted/game_rsa_encrypted: 对应服务器的加密信息（aes_key/aes_iv等）
                       - hall_socket/game_socket: 对应服务器的网络连接socket
                       - hall_sendpackets/game_sendpackets: 发送数据包记录列表（用于后续匹配响应）
                       - loadtest(): 是否为压测模式（返回True/False）
                       - log(): 日志输出方法
                       - locust_env: Locust压测环境对象（压测模式下有效）
        """
        self.player = player  # 保存玩家对象引用

    def run(self, packet_name, json_obj):
        """
        核心执行方法：发送数据包到对应服务器

        参数说明：
        :param packet_name: 协议名称（如"Common_HeartBeatReq"、"CatchFish_GetRoomInfoReq"）
        :param json_obj: 协议内容（JSON字典对象）

        返回值：
        :return: None（游戏socket为空时提前返回，其他情况无返回值）
        """
        # 1. 解析协议前缀，用于判断发送到大厅/游戏服务器
        # 协议命名规则：前缀_功能，例如 CatchFish_GetRoomInfoReq → 前缀CatchFish
        protoFile = packet_name.split('_')[0]

        # 记录发送时间（用于日志/耗时统计）
        timeStamp = time.time()  # 绝对时间戳（秒），用于Locust事件上报
        timeCount = time.perf_counter()  # 高精度时间，用于耗时计算

        # 2. 判断协议归属，选择对应的服务器发送
        # 游戏服务器协议判定规则：
        # - 协议前缀为CatchFish/Game/Treasure
        # - 游戏心跳包：Common_GameHeartBeatReq
        if protoFile in ["CatchFish", "Game", "Treasure"] or packet_name == "Common_GameHeartBeatReq":
            # 2.1 发送到游戏服务器
            # 使用游戏服务器的加密信息打包数据包
            buf, packet = utils.getSendStream(packet_name, json_obj, self.player['game_rsa_encrypted'])

            # 安全检查：游戏socket未连接则直接返回
            if self.player["game_socket"] is None:
                return

            # 判断是否为需要等待响应的协议（在REQ_TO_RES映射表中）
            if packet_name in REQ_TO_RES:
                # 需要等待响应：记录数据包信息（用于后续匹配响应）
                self.player["game_sendpackets"].append((packet_name, packet, "game", timeStamp, timeCount, None))
                self.player["game_socket"].send(buf)  # 发送数据包
            else:
                # 无需等待响应：直接发送
                self.player["game_socket"].send(buf)

                # 压测模式：上报Locust请求事件（用于压测指标统计）
                if self.player.loadtest():
                    request_meta = {
                        "request_type": "game",  # 请求类型（游戏服务器）
                        "name": packet_name,  # 协议名称
                        "start_time": timeStamp,  # 请求开始时间
                        "response_length": 0,  # 响应长度（无响应设为0）
                        "response": None,  # 响应内容（无响应设为None）
                        "context": {},  # 上下文信息
                        "exception": None,  # 异常信息（无异常设为None）
                        "response_time": 0  # 响应耗时（无响应设为0）
                    }
                    # 触发Locust请求事件（用于统计TPS、响应时间等指标）
                    self.player['locust_env'].events.request.fire(**request_meta)
        else:
            # 2.2 发送到大厅服务器
            # 使用大厅服务器的加密信息打包数据包
            buf, packet = utils.getSendStream(packet_name, json_obj, self.player['hall_rsa_encrypted'])

            # 判断是否为需要等待响应的协议（在REQ_TO_RES映射表中）
            if packet_name in REQ_TO_RES:
                # 需要等待响应：记录数据包信息
                self.player["hall_sendpackets"].append((packet_name, packet, "hall", timeStamp, timeCount, None))
                self.player["hall_socket"].send(buf)  # 发送数据包
            else:
                # 无需等待响应：直接发送
                self.player["hall_socket"].send(buf)

                # 压测模式：上报Locust请求事件
                if self.player.loadtest():
                    request_meta = {
                        "request_type": "hall",  # 请求类型（大厅服务器）
                        "name": packet_name,  # 协议名称
                        "start_time": timeStamp,  # 请求开始时间
                        "response_length": 0,  # 响应长度
                        "response": None,  # 响应内容
                        "context": {},  # 上下文信息
                        "exception": None,  # 异常信息
                        "response_time": 0  # 响应耗时
                    }
                    self.player['locust_env'].events.request.fire(**request_meta)

        # 3. 日志输出控制
        # 非压测模式下输出日志，且过滤心跳包（避免日志冗余）
        if not self.player.loadtest():
            # 过滤的心跳包协议列表
            skip_log_packets = [
                "Common_HeartBeatReq",  # 大厅心跳请求
                "Common_GameHeartBeatReq",  # 游戏心跳请求
                "Common_HeartBeatRes",  # 大厅心跳响应
                "Common_GameHeartBeatRes"  # 游戏心跳响应
            ]
            if packet_name not in skip_log_packets:
                # 输出格式化的JSON日志（便于阅读）
                self.player.log(
                    'sendPacket: %s \n %s \n' % (
                        packet_name,
                        json.dumps(json_obj, ensure_ascii=False, sort_keys=False, indent=4)
                    )
                )