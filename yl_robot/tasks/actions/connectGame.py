# -*- coding: utf-8 -*-
# 导入gevent的异步socket模块，用于TCP socket连接（协程化IO）
from gevent import socket
# 导入websocket模块的create_connection方法，用于创建websocket连接
from websocket import create_connection

"""
游戏服务器连接核心类
功能说明：
1. 支持TCP Socket和WebSocket两种连接方式
2. 连接前关闭旧连接，避免连接复用冲突
3. 根据player配置自动选择连接方式
"""


class connectGame():
    # 初始化方法，接收player对象（存储客户端核心状态、连接配置等）
    def __init__(self, player):
        self.player = player  # 保存player对象，用于操作客户端连接状态和日志

    def run(self, ip, port):
        # 非压测模式下，打印连接日志（便于调试和排查连接问题）
        if not self.player.loadtest():
            self.player.log('ConnectToGameServer,IP: %s port:%d' % (ip, port))

        # 若存在旧的游戏服务器连接，先关闭（避免连接句柄泄露和端口占用）
        if self.player['game_socket'] != None:
            self.player['game_socket'].close()

        # 判断是否使用WebSocket连接（通过player的using_websocket配置）
        if not self.player['using_websocket']:
            # 方式1：创建TCP Socket连接（AF_INET=IPv4，SOCK_STREAM=TCP协议）
            self.player['game_socket'] = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # 建立与游戏服务器的TCP连接（指定IP和端口）
            self.player['game_socket'].connect((ip, port))
        else:
            # 方式2：创建WebSocket连接（拼接ws协议地址，格式：ws://IP:端口）
            self.player['game_socket'] = create_connection(f"ws://{ip}:{port}")