# 导入gevent协程库，用于协程休眠和协程销毁操作
import gevent

"""
退出游戏服务器核心类
功能说明：
1. 安全关闭游戏服务器连接，清理游戏相关的协程、状态和资源
2. 停止游戏心跳协程、收包协程，避免协程泄漏
3. 关闭游戏socket连接，清空鱼ID映射表，还原游戏相关状态
"""


class quit_game():
    # 初始化方法，接收player对象（存储游戏连接、协程、状态等核心信息）
    def __init__(self, player):
        self.player = player  # 保存player对象引用

    """
    执行退出游戏服务器的核心逻辑
    流程：停止协程开关→销毁协程→关闭socket→清理状态
    """

    def run(self):
        # 1. 关闭游戏心跳协程开关（标记心跳协程停止运行）
        self.player["heartbeat_game_on"] = False
        # 2. 关闭游戏收包协程开关（标记收包协程停止运行）
        self.player["receive_game_on"] = False

        # 3. 销毁游戏心跳协程（防止协程泄漏）
        if self.player["heartbeat_game_greenlet"] is not None:
            self.player["heartbeat_game_greenlet"].kill()  # 终止协程
            self.player["heartbeat_game_greenlet"] = None  # 清空协程引用

        # 4. 销毁游戏收包协程（防止协程泄漏）
        if self.player["receive_game_greenlet"] is not None:
            self.player["receive_game_greenlet"].kill()  # 终止协程
            self.player["receive_game_greenlet"] = None  # 清空协程引用

        # 5. 协程切换（让出CPU，确保协程销毁操作完成）
        # gevent.sleep(0) 会触发协程调度，让被kill的协程有时间完成退出
        gevent.sleep(0)

        # 6. 关闭游戏socket连接（释放网络资源）
        if self.player['game_socket'] != None:
            self.player['game_socket'].close()  # 关闭socket
            self.player['game_socket'] = None  # 清空socket引用

        # 7. 清空鱼ID映射表（捕鱼游戏专属，避免下次进入游戏时使用旧数据）
        self.player["normal_fish_ids"] = {}