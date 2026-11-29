# -*- coding: utf-8 -*-
"""
数据包发送与响应等待模块
功能：封装发送数据包并同步等待响应的逻辑，支持区分大厅/游戏服务器，包含超时处理机制
"""
from . import utils  # 导入工具模块（包含数据包打包、加密等功能）
import json  # JSON数据处理
import time  # 时间相关操作
import gevent  # 协程库，用于非阻塞等待


class sendPacketAndWaitRes():
    """
    数据包发送并等待响应类
    核心功能：
    1. 根据协议类型自动区分发送到大厅(Hall)或游戏(Game)服务器
    2. 发送加密后的数据包到指定服务器
    3. 同步等待响应（协程非阻塞等待），支持10秒超时机制
    4. 记录发送的数据包信息，便于日志排查
    """

    def __init__(self, player):
        """
        初始化方法

        参数说明：
        :param player: 玩家对象，包含以下核心属性：
                       - hall_rsa_encrypted: 大厅服务器加密信息（aes_key/aes_iv等）
                       - game_rsa_encrypted: 游戏服务器加密信息（aes_key/aes_iv等）
                       - hall_socket/game_socket: 对应服务器的网络连接socket
                       - hall_waitpacket/game_waitpacket: 等待响应的数据包对象
                       - hall_sendpackets/game_sendpackets: 发送数据包记录列表
                       - loadtest(): 是否为压测模式（影响日志输出）
                       - log(): 日志输出方法
        """
        self.player = player  # 保存玩家对象引用

    def run(self, packet_name, json_obj, send_game=False):
        """
        核心执行方法：发送数据包并等待响应

        参数说明：
        :param packet_name: 协议名称（如"Common_HeartBeatReq"、"CatchFish_GetRoomInfoReq"）
        :param json_obj: 协议内容（JSON字典对象）
        :param send_game: 是否强制发送到游戏服务器（默认False，自动判断）

        返回值：
        :return: 响应的Packet对象（成功）/ None（超时）
        """
        # 1. 解析协议前缀，判断默认发送目标（大厅/游戏）
        # 协议名称格式：前缀_功能，如 CatchFish_GetRoomInfoReq → 前缀CatchFish
        protoFile = packet_name.split('_')[0]

        # 判定是否发送到游戏服务器的规则：
        # - 强制指定send_game=True → 发送到游戏服务器
        # - 自动判断：协议前缀为CatchFish/Game/Treasure，或协议为Common_GameHeartBeatReq → 发送到游戏服务器
        if send_game:
            is_game = True
        else:
            is_game = protoFile in ["CatchFish", "Game", "Treasure"] or packet_name == "Common_GameHeartBeatReq"

        # 记录发送时间戳（用于日志和超时计算）
        timeStamp = time.time()  # 绝对时间戳（秒）
        timeCount = time.perf_counter()  # 高精度时间（用于计算耗时）

        # 2. 根据目标服务器（大厅/游戏）选择对应的加密信息和发送通道
        if is_game:
            # 游戏服务器：使用游戏加密信息打包数据包
            # 此处调整打包位置，确保根据目标服务器选择正确的密钥/IV
            buf, packet = utils.getSendStream(packet_name, json_obj, self.player['game_rsa_encrypted'])

            # 记录等待响应的数据包（用于后续匹配响应）
            self.player["game_waitpacket"] = packet
            # 记录发送的数据包信息（用于日志/排查）
            self.player["game_sendpackets"].append((packet_name, packet, "game", timeStamp, timeCount, None))
            # 通过游戏socket发送数据包
            self.player["game_socket"].send(buf)
        else:
            # 大厅服务器：使用大厅加密信息打包数据包
            buf, packet = utils.getSendStream(packet_name, json_obj, self.player['hall_rsa_encrypted'])

            # 记录等待响应的数据包
            self.player["hall_waitpacket"] = packet
            # 记录发送的数据包信息
            self.player["hall_sendpackets"].append((packet_name, packet, "hall", timeStamp, timeCount, None))
            # 通过大厅socket发送数据包
            self.player["hall_socket"].send(buf)

        # 3. 非压测模式下输出详细日志（便于调试）
        if not self.player.loadtest():
            self.player.log(
                'sendPacketAndWaitRes: %s \n %s \n' % (
                    packet_name,
                    json.dumps(json_obj, ensure_ascii=False, sort_keys=False, indent=4)
                )
            )

        # 4. 循环等待响应（协程非阻塞等待）
        while True:
            # 检查是否收到响应：
            # - 等待的数据包对象被替换 → 表示收到了响应
            # - 对比packet对象，确保是当前请求的响应
            if is_game:
                # 游戏服务器响应检查
                if (self.player["game_waitpacket"] is not None and
                        self.player["game_waitpacket"] is not packet):
                    return self.player["game_waitpacket"]  # 返回响应的Packet对象
            else:
                # 大厅服务器响应检查
                if (self.player["hall_waitpacket"] is not None and
                        self.player["hall_waitpacket"] is not packet):
                    return self.player["hall_waitpacket"]  # 返回响应的Packet对象

            # 协程休眠0.3秒（非阻塞等待，避免CPU空转）
            gevent.sleep(0.3)

            # 5. 超时判断（超过10秒未收到响应则返回None）
            if (time.perf_counter() - timeCount) > 10:
                # 清空等待标记，避免影响后续请求
                if is_game:
                    self.player["game_waitpacket"] = None
                else:
                    self.player["hall_waitpacket"] = None
                return None  # 超时返回None