# -*- coding: utf-8 -*-
"""
退出房间处理模块
功能：
1. 处理捕鱼游戏房间退出的完整流程
2. 发送站起请求、清理游戏状态、重连大厅服务器
3. 重新登录验证，恢复大厅连接状态
"""


class quitRoom():
    """
    退出捕鱼房间类
    核心流程：
    1. 标记退出状态 → 发送站起请求 → 重连大厅服务器
    2. 清理游戏相关状态 → 重置子弹ID → 重新登录验证
    适用于捕鱼游戏（CatchFish）房间退出场景，确保状态清理和连接恢复
    """

    def __init__(self, player):
        """
        初始化方法

        参数说明：
        :param player: 玩家对象，包含核心属性：
                       - leave_room: 退出房间状态标记
                       - uid: 玩家唯一标识
                       - account/password: 登录账号密码
                       - deviceid/tdid: 设备标识
                       - room_bulletId: 房间内子弹ID
                       - 核心方法：sendPacket/sendPacketAndWaitRes（发送数据包）、reconnect_hall（重连大厅）、quit_game（退出游戏）
        """
        self.player = player  # 保存玩家对象引用

    def run(self):
        """
        核心执行方法：执行退出房间的完整流程

        流程说明：
        1. 标记退出状态 → 防止重复操作/状态异常
        2. 发送站起请求 → 通知游戏服务器退出房间
        3. 重连大厅服务器 → 恢复大厅连接
        4. 清理游戏状态 → 关闭游戏连接、重置游戏相关参数
        5. 重新登录验证 → 确保大厅会话有效性
        """
        # 1. 标记退出房间状态（业务层状态标记，防止重复退出/状态混乱）
        self.player['leave_room'] = True

        # 2. 发送捕鱼站起请求（通知游戏服务器退出当前房间）
        # 协议：CatchFish_StandUpReq，参数包含玩家UID
        self.player.sendPacket("CatchFish_StandUpReq", {"uid": self.player["uid"]})

        # 3. 重连大厅服务器（确保退出房间后大厅连接正常）
        self.player.reconnect_hall()

        # 4. 退出游戏清理（关闭游戏socket、清理游戏相关状态）
        self.player.quit_game()

        # 5. 重置房间子弹ID（恢复初始值，避免重进房间时ID冲突）
        self.player['room_bulletId'] = 1000

        # 6. 发送重新登录请求并等待响应（确保大厅会话有效性）
        # 协议：Login_BackLoginReq（后台登录请求），包含完整的登录参数
        self.player.sendPacketAndWaitRes(
            "Login_BackLoginReq",
            {
                "name": self.player["account"],  # 登录账号
                "password": self.player["password"],  # 登录密码
                "deviceId": self.player['deviceid'],  # 设备ID
                "platformId": "android",  # 平台标识（安卓）
                "channel": "ylianyunnubia_dev",  # 渠道标识
                "channelTag": "ylianyunnubia_dev",  # 渠道标签
                "tdid": self.player['deviceid'],  # 设备唯一标识（同deviceId）
                "clientVersion": "1.0.67.19",  # 客户端版本号
                "guiyinV2": 1  # 归因版本标识（V2）
            }
        )