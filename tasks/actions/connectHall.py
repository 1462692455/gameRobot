# -*- coding: utf-8 -*-
# 导入gevent的异步socket模块，用于TCP socket连接（适配协程化异步IO场景）
from gevent import socket
# 导入websocket模块的create_connection方法，用于创建WebSocket连接
from websocket import create_connection

"""
大厅服务器连接核心类
功能说明：
1. 支持TCP Socket和WebSocket两种连接方式（根据配置自动切换）
2. 连接前关闭旧连接，避免连接句柄泄露、端口占用或连接复用冲突
3. 非压测模式下打印连接日志，便于调试和问题排查
"""


class connectHall():
    # 初始化方法，接收player对象（存储客户端核心状态、连接配置、日志方法等）
    def __init__(self, player):
        self.player = player  # 保存player对象，用于操作客户端连接状态和日志输出

    def run(self, ip, port):
        # 非压测模式下打印连接日志（压测模式下关闭日志以提升性能）
        if not self.player.loadtest():
            self.player.log('ConnectToHallServer,IP: %s port:%d' % (ip, port))

        # 若存在旧的大厅服务器连接，先关闭（避免多个连接句柄导致的资源泄漏）
        if self.player['hall_socket'] != None:
            self.player['hall_socket'].close()

        # 根据player的using_websocket配置，选择连接方式
        if not self.player['using_websocket']:
            # 方式1：创建TCP Socket连接（AF_INET=IPv4协议，SOCK_STREAM=TCP字节流）
            self.player['hall_socket'] = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # 建立与大厅服务器的TCP连接（传入IP和端口元组）
            self.player['hall_socket'].connect((ip, port))
        else:
            # 方式2：创建WebSocket连接（拼接ws协议地址，格式为ws://IP:端口）
            self.player['hall_socket'] = create_connection(f"ws://{ip}:{port}")