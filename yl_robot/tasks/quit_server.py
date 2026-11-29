# 导入gevent协程库，用于协程休眠和调度，确保协程安全终止
import gevent

"""
全量退出服务器核心类
功能说明：
1. 统一清理大厅+游戏服务器的所有连接、协程和状态，是quit_hall + quit_game的整合版
2. 按「停止协程→协程调度→关闭socket→清理业务数据」流程执行，避免资源泄漏
3. 适配客户端整体退出、重连等场景，一次性释放所有服务器相关资源
"""


class quit_server():
    # 初始化方法，接收player对象（存储大厅/游戏的连接、协程、状态等核心信息）
    def __init__(self, player):
        self.player = player  # 保存player对象引用，统一操作所有服务器资源

    """
    执行全量退出服务器的核心方法
    流程：
    1. 停止大厅/游戏的心跳/收包协程（标记开关+销毁协程）
    2. 协程调度休眠，确保协程完全终止
    3. 关闭游戏/大厅socket连接
    4. 清空捕鱼游戏专属的鱼ID映射表
    """

    def run(self):
        # ========== 第一步：停止大厅心跳协程 ==========
        # 标记大厅心跳协程开关为False（协程内部循环会自行退出）
        self.player["heartbeat_on"] = False
        # 销毁大厅心跳协程（防止协程后台运行导致资源泄漏）
        if self.player["heartbeat_greenlet"] is not None:
            self.player["heartbeat_greenlet"].kill()  # 终止协程
            self.player["heartbeat_greenlet"] = None  # 清空协程引用

        # ========== 第二步：停止游戏心跳协程 ==========
        # 标记游戏心跳协程开关为False
        self.player["heartbeat_game_on"] = False
        # 销毁游戏心跳协程
        if self.player["heartbeat_game_greenlet"] is not None:
            self.player["heartbeat_game_greenlet"].kill()
            self.player["heartbeat_game_greenlet"] = None

        # ========== 第三步：停止游戏收包协程 ==========
        # 标记游戏收包协程开关为False
        self.player["receive_game_on"] = False
        # 销毁游戏收包协程
        if self.player["receive_game_greenlet"] is not None:
            self.player["receive_game_greenlet"].kill()
            self.player["receive_game_greenlet"] = None

        # ========== 第四步：停止大厅收包协程 ==========
        # 标记大厅收包协程开关为False
        self.player["receive_hall_on"] = False
        # 销毁大厅收包协程
        if self.player["receive_hall_greenlet"] is not None:
            self.player["receive_hall_greenlet"].kill()
            self.player["receive_hall_greenlet"] = None

        # ========== 第五步：协程调度休眠 ==========
        # 休眠0.1秒，让被kill的协程有足够时间完成终止流程
        # 避免socket关闭时，协程还在尝试读写数据导致异常
        gevent.sleep(0.1)

        # ========== 第六步：关闭游戏socket连接 ==========
        if self.player['game_socket'] != None:
            self.player['game_socket'].close()  # 关闭游戏TCP/WebSocket连接
            self.player['game_socket'] = None  # 清空socket引用

        # ========== 第七步：关闭大厅socket连接 ==========
        if self.player['hall_socket'] != None:
            self.player['hall_socket'].close()  # 关闭大厅TCP/WebSocket连接
            self.player['hall_socket'] = None  # 清空socket引用

        # ========== 第八步：清理捕鱼游戏专属数据 ==========
        # 清空鱼ID映射表，避免下次进入游戏时使用旧数据
        self.player["normal_fish_ids"] = {}