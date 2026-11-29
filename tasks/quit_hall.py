# 导入gevent协程库，用于协程休眠和协程销毁后的调度
import gevent

"""
退出大厅服务器核心类
功能说明：
1. 优雅关闭大厅服务器连接，包含协程停止、状态重置、socket关闭三大核心步骤
2. 避免协程泄漏和连接残留，保证资源完全释放
3. 非阻塞操作，适配协程化的客户端架构
"""


class quit_hall():
    # 初始化方法，接收player对象（存储大厅连接、协程、状态等核心信息）
    def __init__(self, player):
        self.player = player  # 保存player对象引用，用于操作大厅连接和协程

    """
    执行退出大厅服务器的核心方法
    流程：停止心跳/收包协程 → 协程调度 → 关闭socket连接 → 重置状态
    """

    def run(self):
        # 1. 重置大厅心跳开关（标记心跳协程应停止运行）
        self.player["heartbeat_on"] = False
        # 2. 重置大厅收包开关（标记收包协程应停止运行）
        self.player["receive_hall_on"] = False

        # 3. 停止并销毁大厅心跳协程（防止协程泄漏）
        if self.player["heartbeat_greenlet"] is not None:
            self.player["heartbeat_greenlet"].kill()  # 终止协程
            self.player["heartbeat_greenlet"] = None  # 清空协程引用

        # 4. 停止并销毁大厅收包协程（防止协程泄漏）
        if self.player["receive_hall_greenlet"] is not None:
            self.player["receive_hall_greenlet"].kill()  # 终止协程
            self.player["receive_hall_greenlet"] = None  # 清空协程引用

        # 5. 协程调度切换（gevent.sleep(0)）：让被kill的协程有时间完成退出逻辑
        # 避免socket关闭时协程还在尝试读写数据，导致异常
        gevent.sleep(0)

        # 6. 关闭大厅socket连接（释放网络资源）
        if self.player['hall_socket'] != None:
            self.player['hall_socket'].close()  # 关闭TCP/WebSocket连接
            self.player['hall_socket'] = None  # 清空socket引用，避免空指针