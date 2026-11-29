# -*- coding: utf-8 -*-
# 导入日志模块（venv内置logger，用于打印回放过程日志）
from venv import logger

# 导入录制记录相关模块（包含操作步骤的存储/解析）
from .records import *
# 导入时间模块，用于时间戳计算和间隔控制
import time
# 导入随机模块，用于房间ID/服务器ID的随机选择
import random
# 导入深拷贝模块，用于避免修改原始数据包字典
import copy
# 导入gevent协程库，用于非阻塞休眠
import gevent
# 导入鱼ID映射配置模块（鱼ExcelID与击打协议的映射）
from .actions import fishIdToHit

"""
操作步骤回放核心类
功能说明：
1. 加载录制的操作步骤记录（Record_Steps），按时间戳还原客户端行为
2. 针对不同协议类型做动态参数替换（账号、设备ID、鱼ID等）
3. 过滤下行包、心跳包等无需回放的数据包
4. 处理房间进入、游戏登录、捕鱼击打等核心业务场景的特殊逻辑
"""


class playback():
    # 初始化方法，接收player对象（存储客户端连接、账号、配置等核心信息）
    def __init__(self, player):
        self.player = player  # 保存player对象引用
        self.Records = None  # 初始化操作记录列表（加载录制文件后赋值）

    """
    执行操作步骤回放的核心方法
    参数：
        records_name: 录制播放的文件名称（对应Record_Steps所在的模块名）
        注：原cycles_num参数已注释，保留兼容痕迹，当前版本仅按原始步骤回放
    """

    # def run(self, records_name, cycles_num=0):
    def run(self, records_name):
        # 1. 首次执行时加载录制的操作记录
        if self.Records is None:
            # 动态加载指定名称的录制记录（eval执行模块名+Record_Steps，获取步骤列表）
            self.Records = eval(records_name + ".Record_Steps")
            # 初始化回放索引（从第0步开始）
            self.player['playback_index'] = 0
            # 记录回放开始的时间戳（用于计算步骤执行间隔）
            self.player['playback_start_timestamp'] = time.time()
            # 记录总步骤数（用于判断回放是否完成）
            self.player['playback_record_len'] = len(self.Records)
            # 记录第一条步骤的时间戳（作为时间基准，计算相对时间）
            self.player['playback_record_timestamp'] = self.Records[0]["timestamp"]

        # 2. 循环执行所有操作步骤（直到索引超出总步骤数）
        while self.player['playback_index'] < self.player['playback_record_len']:
            # 3. 过滤无需回放的数据包（下行包、心跳包、下载包）
            current_step = self.Records[self.player["playback_index"]]
            if (
                    current_step["type"] == "down"  # 过滤下行包（服务器→客户端，无需回放）
                    or current_step["name"] == "Common_HeartBeatReq"  # 过滤大厅心跳包
                    or current_step["name"] == "Common_GameHeartBeatReq"  # 过滤游戏心跳包
                    or current_step["name"].startswith("DownLoad_")  # 过滤下载相关请求
            ):
                self.player["playback_index"] += 1  # 跳过当前步骤，索引+1
                continue

            # 4. 按时间戳控制步骤执行（保证回放节奏与录制时一致）
            now_time = time.time()  # 当前时间戳
            # 计算录制时该步骤的相对时间 vs 回放时的已用时间
            time_diff_record = current_step["timestamp"] - self.player['playback_record_timestamp']
            time_diff_playback = now_time - self.player['playback_start_timestamp']
            if time_diff_playback >= time_diff_record:
                # 5. 获取当前步骤的协议名和数据包内容
                packet_name = current_step["name"]
                packet_json = current_step["packet"]

                # ========== 协议专属参数替换逻辑 ==========
                # 6. 大厅重登请求（Login_BackLoginReq）：处理重连逻辑
                if packet_name == "Login_BackLoginReq":
                    # 大厅连接断开时，先重连大厅
                    if self.player['hall_socket'] is None:
                        self.player.reconnect_hall()
                    # 退出游戏（保证重登前清理游戏连接）
                    self.player.quit_game()

                # 7. 游戏登录请求（Game_LoginReq）：替换账号/密码/设备ID为当前player的信息
                if packet_name == "Game_LoginReq":
                    packet_json = copy.deepcopy(packet_json)  # 深拷贝避免修改原始数据
                    packet_json["name"] = self.player["account"]  # 替换登录账号
                    packet_json["password"] = self.player["password"]  # 替换登录密码
                    packet_json["deviceId"] = self.player['deviceid']  # 替换设备ID

                # 8. 捕鱼发炮请求（CatchFish_FireBulletReq）：替换发炮时间（适配服务器时间差）
                if packet_name == "CatchFish_FireBulletReq":
                    packet_json = copy.deepcopy(packet_json)
                    # 计算当前发炮时间（基于服务器-客户端时间差，避免时间戳过期）
                    packet_json["fireTime"] = (int(time.time() * 1000) - self.player[
                        "serverClientTimeDiff"]) % 100000000

                # 9. 捕鱼击打鱼请求（CatchFish_BulletHitFishReq）：替换鱼ID（ExcelID→运行时ID）
                if packet_name == "CatchFish_BulletHitFishReq":
                    # 检查鱼ExcelID是否在当前玩家的有效鱼ID映射中
                    if packet_json['fishExcelId'] in self.player["normal_fish_ids"]:
                        packet_json = copy.deepcopy(packet_json)
                        # 替换为运行时的真实鱼ID
                        packet_json["fishId"] = self.player["normal_fish_ids"][packet_json['fishExcelId']]
                    else:
                        # 无效鱼ID，跳过该步骤
                        self.player['playback_index'] += 1
                        continue

                # 10. 捕鱼相关请求：替换UID为当前玩家UID
                if packet_name.startswith("CatchFish_") and packet_name.endswith("Req") and "uid" in packet_json:
                    packet_json = copy.deepcopy(packet_json)
                    packet_json["uid"] = self.player["uid"]  # 替换为当前玩家UID

                # 11. 特殊鱼击打请求：替换鱼ID（ExcelID→运行时ID）
                if packet_name.startswith("CatchFish_Hit") or (
                        packet_name.startswith("CatchFish_BulletHit")
                        and packet_name != "CatchFish_BulletHitFishReq"
                ):  # special fish（特殊鱼击打）
                    # 检查鱼ExcelID是否有效
                    if 'fishExcelId' in packet_json and packet_json['fishExcelId'] in self.player["normal_fish_ids"]:
                        packet_json = copy.deepcopy(packet_json)
                        packet_json["fishId"] = self.player["normal_fish_ids"][packet_json['fishExcelId']]
                    else:
                        # 无效鱼ID，跳过该步骤
                        self.player['playback_index'] += 1
                        continue

                # 12. 大厅重登请求：补充替换TDID等字段
                if packet_name == "Login_BackLoginReq":
                    packet_json = copy.deepcopy(packet_json)
                    packet_json["name"] = self.player["account"]  # 替换账号
                    packet_json["password"] = self.player["password"]  # 替换密码
                    packet_json["deviceId"] = self.player['deviceid']  # 替换设备ID
                    packet_json["tdid"] = self.player['deviceid']  # 替换TDID（复用设备ID）

                # 13. 房间服务器列表请求（Room_SrvListRoomReq）：随机选择服务器ID
                if packet_name == "Room_SrvListRoomReq":
                    packet_json = copy.deepcopy(packet_json)
                    # 从可用房间服务器列表中随机选一个
                    self.player["choice_svr_id"] = random.choice(self.player["room_srv_list"])
                    packet_json["serverId"] = self.player["choice_svr_id"]  # 替换服务器ID

                # 14. 加入房间请求（Room_JoinRoomReq）：替换服务器ID和房间ID
                if packet_name == "Room_JoinRoomReq":
                    packet_json = copy.deepcopy(packet_json)
                    packet_json["serverId"] = self.player["choice_svr_id"]  # 替换为已选服务器ID
                    packet_json["roomId"] = random.choice(self.player["room_id_list"])  # 随机选房间ID

                # ========== 批量发送逻辑（已注释，保留兼容） ==========
                # """ 新增演练上限包限制，去除login等关键包，其他直接发送100-300次"""
                # filter_list = ["Login_LogoutReq", "Login_LoginReq",
                #                "Game_LoginReq", "Room_EnterRoomReq", "CatchFish_StandUpReq"]
                # if cycles_num != 0 and packet_name not in filter_list :
                #     for i in range(cycles_num):
                #         self.player.sendPacket(packet_name, packet_json)
                #         logger.info(f"发送次数: {i}， reqName：{packet_name}")

                # ========== 发送数据包 ==========
                self.player.sendPacket(packet_name, packet_json)  # 非阻塞发送数据包

                # ========== 发送后特殊逻辑处理 ==========
                # 15. 进入房间请求（Room_EnterRoomReq）：等待游戏连接建立
                if packet_name == "Room_EnterRoomReq":
                    while True:
                        # 循环检查游戏socket是否建立，未建立则休眠0.1秒
                        if self.player['game_socket'] is None:
                            gevent.sleep(0.1)
                        else:
                            break  # 连接建立，退出等待

                # 16. 捕鱼起身请求（CatchFish_StandUpReq）：重连大厅+退出游戏
                if packet_name == "CatchFish_StandUpReq":
                    self.player.reconnect_hall()  # 重连大厅
                    self.player.quit_game()  # 退出游戏

                # 17. 游戏登录请求：退出大厅连接（游戏登录后不再需要大厅连接）
                if packet_name == "Game_LoginReq":
                    self.player.quit_hall()  # 退出大厅

                # 18. 步骤执行完成，索引+1
                self.player['playback_index'] += 1

            # 19. 索引超出总步骤数，退出循环
            elif self.player['playback_index'] >= self.player['playback_record_len']:
                break

            # 20. 时间未到，休眠0.3秒后继续检查
            else:
                gevent.sleep(0.3)
                continue

        # 3. 回放完成后的重置逻辑
        if self.player['playback_index'] >= self.player['playback_record_len']:
            self.player.idle(2)  # 闲置2秒（模拟玩家操作间隔）
            # 重置回放状态，为下一次回放做准备
            self.player['playback_index'] = 0
            self.player['playback_start_timestamp'] = time.time()
            self.Records = None  # 清空记录，下次执行重新加载