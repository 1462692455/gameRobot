# -*- coding: utf-8 -*-
# 导入时间模块，用于鱼表过期时间计算
import time
# 导入gevent协程库，用于异步任务和休眠
import gevent
# 导入日志模块（venv为自定义日志模块，非标准库）
from venv import logger

# 导入当前目录下的utils工具模块
from . import utils
# 从工具模块导入生成AES密钥和初始化向量(IV)的函数
from .utils import gen_aes_key_and_iv

"""
进入游戏房间核心类
功能说明：
1. 根据房间ID配置对应渔场ID，发送进入房间请求
2. 支持RSA+AES加密协商，建立安全通信
3. 发送登录、坐下、道具数量等核心游戏请求
4. 启动心跳协程和鱼表过期清理协程，维持房间内通信
"""


class enterRoom():
    # 初始化方法，接收player对象（存储玩家账号、连接、配置等核心信息）
    def __init__(self, player):
        self.player = player

    '''
    房间ID与游戏场景映射表（业务常量）：
    祥瑞福狮："roomType": 1, "roomSubType": 11
    魅狐幻境："roomType": 1, "roomSubType": 12
    核能巨兽："roomType": 1, "roomSubType": 13
    金刚力士："roomType": 1, "roomSubType": 14
    天王降世："roomType": 1, "roomSubType": 15
    虎啸山河："roomType": 1, "roomSubType": 22
    水泊梁山4,5,6: 17,18,23
    西游4,5,6: 20,21,24
    机甲三国4,5,6: 25,26,27
    测试房间: 50,51
    '''

    def run(self, roomid, clientDateVersion=20250612, fishCardVersion=1, clientVersionStr='1.0.67.19',
            is_rsa_aes_switch=False):
        # 设置游戏服务器加密开关状态（控制是否启用RSA+AES加密）
        self.player['game_ase_status'] = is_rsa_aes_switch

        # 房间ID到渔场ID的映射表（渔场ID用于客户端渲染对应游戏场景）
        roomid_to_fishid = {
            11: 1,  # 祥瑞福狮
            12: 2,  # 魅狐幻镜
            13: 3,  # 核能巨兽
            14: 4,  # 金刚力士
            15: 2,  # 天王降世
            22: 5,  # 呼啸山河
            30: 5,  # 神秘秘境
            20: 4,  # 西游秘境1
            21: 5,  # 西游秘境2
            24: 3,  # 西游秘境3
            25: 4,  # 机甲三国4
            26: 5,  # 机甲三国5
            27: 3,  # 机甲三国6
            50: 5  # 测试房间
        }

        # 将当前房间对应的渔场ID存入player对象，供后续游戏逻辑使用
        self.player['fish_id_hundred'] = roomid_to_fishid[roomid]

        # 发送进入房间请求数据包
        self.player.sendPacket(
            "Room_EnterRoomReq",  # 数据包类型：进入房间请求
            {
                "roomType": 1,  # 房间大类：捕鱼游戏（固定值1）
                "roomSubType": roomid,  # 房间子类型：传入的具体房间ID
                "clientDateVersion": clientDateVersion,  # 客户端配置日期版本
                "fishCardVersion": fishCardVersion  # 鱼卡版本号
            }
        )

        # 循环等待游戏socket连接建立完成（避免后续发包失败）
        while True:
            if self.player['game_socket'] is None:
                gevent.sleep(0.3)  # 协程休眠0.3秒，轮询检测连接状态
            else:
                break  # 连接建立完成，退出循环

        # 如果启用RSA+AES加密，执行密钥协商流程
        if is_rsa_aes_switch:
            # 生成RSA加密的AES密钥、IV，并保存到player对象中
            self.player["game_rsa_encrypted"]['rsa_key'], self.player["game_rsa_encrypted"]['aes_key'], \
            self.player["game_rsa_encrypted"]['aes_iv'] = gen_aes_key_and_iv()
            # 发送RSA密钥交换请求，阻塞等待响应（确保密钥协商完成）
            self.player.sendPacketAndWaitRes(
                "Common_RsaExchangeKeyReq",  # 数据包类型：RSA密钥交换请求
                {
                    "key": self.player["game_rsa_encrypted"]['rsa_key']  # 加密后的AES密钥
                },
                True  # 是否阻塞等待响应：是（必须等密钥交换完成才能继续）
            )
            # 打印密钥交换日志，便于调试
            print("发送一次渔场密钥，Common_RsaExchangeKeyReq", self.player["game_rsa_encrypted"])
            gevent.sleep(1)  # 休眠1秒，确保密钥生效

        # 启动游戏服务器心跳协程（维持连接，防止被服务器踢下线）
        self.player["heartbeat_game_greenlet"] = gevent.spawn(utils.heartbeatGameCoroutine, self.player)

        # 发送游戏登录请求（阻塞等待响应，完成登录流程）
        self.player.sendPacketAndWaitRes(
            "Game_LoginReq",  # 数据包类型：游戏登录请求
            {
                "name": self.player["account"],  # 玩家账号
                "password": self.player["password"],  # 玩家密码
                "deviceId": self.player['deviceid'],  # 设备ID
                "platformId": "android",  # 平台ID：安卓
                "channel": "dev",  # 渠道：开发环境
                "channelTag": "dev",  # 渠道标签：开发环境
                "closeHallLink": 1  # 是否关闭大厅连接：是（进入游戏后断开大厅）
            }
        )

        # 执行退出大厅操作（断开与大厅服务器的连接）
        self.player.quit_hall()

        # 发送坐下请求（进入游戏座位，开始游戏）
        self.player.sendPacketAndWaitRes(
            "CatchFish_SitDownReq",  # 数据包类型：捕鱼游戏坐下请求
            {
                "type": 1,  # 坐下类型：普通坐下
                "errType": 10001,  # 错误类型：默认值
                "fishCardVersion": "1",  # 鱼卡版本
                "furySkillVersion": 1,  # 狂暴技能版本
                "itemfallVersion": 1,  # 物品掉落版本
                "switchrooms": 0,  # 是否切换房间：否
                "chkgoldbig": 1,  # 是否检测大额金币：是
                "trillionVersion": 2,  # 万亿分版本
                "warGoldRankVersion": 1,  # 金币战排名版本
                "newClient": 1,  # 是否新客户端：是
                "warriorVersion": 2,  # 武将版本
                "worldTravelVersion": 2,  # 环球旅行版本
                "timeLimitBatteryVersion": 1,  # 限时炮台版本
                "clientDateVersion": clientDateVersion,  # 客户端配置日期版本
                "divineTroopsVersion": 1,  # 神兵版本
                "warriorFetterVersion": 1,  # 武将羁绊版本
                # "clientVersionStr": clientVersionStr  # 客户端版本字符串（注释保留，按需启用）
            }
        )

        # 发送所有道具数量请求（获取玩家当前道具列表）
        self.player.sendPacketAndWaitRes(
            "CatchFish_AllItemCountReq",  # 数据包类型：道具数量请求
            {
                "code": 1  # 请求码：默认1
            }
        )

        # 发送战斗单位状态请求（获取房间内其他玩家/炮台状态）
        self.player.sendPacketAndWaitRes(
            "CatchFish_BattleUnitStatusReq",  # 数据包类型：战斗单位状态请求
            {
                "code": 1  # 请求码：默认1
            }
        )

        # 发送鱼信息请求（获取当前房间的鱼群配置信息）
        self.player.sendPacketAndWaitRes(
            "CatchFish_FishInfoReq",  # 数据包类型：鱼信息请求
            {
                "roomId": roomid  # 房间ID：当前进入的房间
            }
        )

        # 初始化房间子弹ID（用于发射子弹的唯一标识）
        self.player['room_bulletId'] = 1000

        # 休眠5秒，等待服务器下发鱼出生协议（确保鱼表数据加载完成）
        gevent.sleep(5)

        # 设置离开房间标记为False（标记玩家当前在房间内）
        self.player['leave_room'] = False

        '''
        新增：后台维持场景中鱼表，删除过期鱼
        功能：定期清理玩家本地缓存的过期鱼数据，防止内存泄漏
        '''

        def expireFish(player):
            # 循环清理过期鱼，直到玩家离开房间
            while not self.player['leave_room']:
                keys = []  # 存储需要删除的过期鱼ID
                now_time = time.perf_counter()  # 获取当前高精度时间

                # 遍历本地鱼表，筛选过期鱼ID
                for k, v in player["normal_fish_ids"].items():
                    # 判断鱼的过期时间是否小于当前时间
                    if now_time > v[1]:
                        keys.append(k)  # 记录过期鱼ID

                # 删除所有过期鱼数据
                for k in keys:
                    del player["normal_fish_ids"][k]

                # 每3秒清理一次，降低性能消耗
                gevent.sleep(3)

        # 启动鱼表清理协程（异步执行，不阻塞主线程）
        gevent.spawn(expireFish, self.player)