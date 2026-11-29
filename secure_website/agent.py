# -*- coding: UTF-8 -*-
import threading
import socket, select, socketserver, struct
import binascii

import time
import os
from translater import Translater, Agent_Sockets, Automodifier  # 导入协议解析/篡改相关模块

# 全局变量：当前活跃的连接数
Connect_Count = 0


# 自定义TCPServer类：支持多线程 + 端口复用
class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True  # 允许地址复用，避免端口占用问题


# Socks5代理服务器核心类：处理客户端的Socks5连接请求 + 数据包捕获/篡改/转发
class Socks5Server(socketserver.StreamRequestHandler):
    def __init__(self, request, client_address, server):
        # 初始化客户端/服务器socket
        self.client_sock = None  # 客户端连接socket
        self.server_sock = None  # 目标服务器连接socket
        # 调用父类初始化方法
        socketserver.StreamRequestHandler.__init__(self, request, client_address, server)

    # 向目标服务器发送数据包（上行）
    def send_packet(self, sendbuf):
        if not self.server_sock == None:
            if self.server_sock.send(sendbuf) <= 0:
                return False
            else:
                return True
        else:
            return False

    # 向客户端发送数据包（下行）
    def send_client_packet(self, sendbuf):
        if not self.client_sock == None:
            if self.client_sock.send(sendbuf) <= 0:
                return False
            else:
                return True
        else:
            return False

    # 核心方法：处理TCP数据转发 + 数据包捕获/篡改/拦截
    def handle_tcp(self, sock, remote):
        # 绑定客户端/服务器socket到当前实例
        self.client_sock = sock  # 客户端socket
        self.server_sock = remote  # 目标服务器socket

        # 初始化文件描述符集合（用于select监听）
        fdset = [sock, remote]
        # 获取连接信息
        sock_port = remote.getpeername()[1]  # 目标服务器端口（int）
        sock_client = sock.getpeername()[0]  # 客户端IP（str）
        sock_server = remote.getpeername()[0]  # 目标服务器IP（str）

        # 初始化Agent_Sockets（全局连接管理字典）：存储客户端的连接/捕获/篡改等配置
        if sock_client in Agent_Sockets:
            # 客户端已存在：更新服务器-端口-socket映射
            if sock_server in Agent_Sockets[sock_client]["server"]:
                Agent_Sockets[sock_client]["server"][sock_server]["sockets"][sock_port] = self
            else:
                Agent_Sockets[sock_client]["server"][sock_server] = {"sockets": {sock_port: self}}
        else:
            # 客户端首次连接：初始化完整配置
            Agent_Sockets[sock_client] = {
                "server": {sock_server: {"sockets": {sock_port: self}}},  # 服务器-端口-socket映射
                "project": "",  # 用于解析协议的项目名（undefine为原始字节流）
                "capture": False,  # 是否开启数据包捕获（前端控制）
                "capture_starttime": 0,  # 捕获开始时间戳
                "capture_filepath": "",  # 捕获数据的本地存储路径
                "processing_server": [],  # 目标服务器白名单（空=所有服务器）
                "processing_port": [],  # 目标端口白名单（空=所有端口）
                "datalist_index": 0,  # 捕获列表索引（前端显示用）
                "datalist": {},  # 捕获的数据包列表（key=index, value=协议数据）
                "hidelist_index": 0,  # 隐藏列表索引
                "hidelist": {},  # 隐藏的数据包列表（前端不显示）
                "sendedlist_index": 0,  # 已发送列表索引
                "sendedlist": {},  # 已发送的数据包列表
                "sendplanlist_index": 0,  # 预发送列表索引
                "sendplanlist": {},  # 预发送的数据包列表
                # 自动篡改配置（上行）：指定服务器/客户端/端口 + 协议索引列表
                "automodify_up": {"server": "", "client": "", "port": 0, "list": []},
                # 自动篡改配置（下行）：指定服务器/客户端/端口 + 协议索引列表
                "automodify_down": {"server": "", "client": "", "port": 0, "list": []},
                "automodify_index": 0,  # 自动篡改列表索引
                "automodify_list": {},  # 自动篡改的数据包列表
                "block_up": False,  # 是否拦截上行包（拦截时暂存，停止时批量发送）
                "save_packets": False,  # 是否将捕获数据保存为JSON文件
                "save_proto_bytes": False,  # 是否同时保存protobuf二进制流
                "translater": Translater(sock_client),  # 协议解析器（处理数据包编解码）
                "modifier": Automodifier(sock_client)  # 协议篡改器（处理自动篡改逻辑）
            }

        # 更新全局连接数
        global Connect_Count
        Connect_Count += 1

        # 上行包拦截缓冲区：拦截时暂存数据包
        block_up_buf = b''

        # 核心数据转发循环：监听客户端/服务器socket，转发数据并处理捕获/篡改/拦截
        while True:
            # select监听：等待socket可读（超时无限）
            r, w, e = select.select(fdset, [], [])

            # 1. 处理客户端→服务器（上行）数据
            if sock in r:
                try:
                    # 读取客户端发送的数据包（最大65536字节）
                    buf = sock.recv(65536)
                    if not buf:  # 客户端关闭连接
                        break
                except socket.error as e:  # 网络错误
                    break

                # 上行包拦截逻辑：如果开启拦截，暂存数据包
                if Agent_Sockets[sock_client]["block_up"] == True:
                    # 仅拦截指定服务器/端口的数据包（白名单机制）
                    if (sock_server in Agent_Sockets[sock_client]["processing_server"] or
                        len(Agent_Sockets[sock_client]["processing_server"]) == 0) and (
                            sock_port in Agent_Sockets[sock_client]["processing_port"] or
                            len(Agent_Sockets[sock_client]["processing_port"]) == 0):
                        block_up_buf += buf
                        continue  # 跳过转发，暂存数据
                # 停止拦截时：将暂存的数据包拼接到当前buf，一并转发
                elif len(block_up_buf) > 0:
                    buf = block_up_buf + buf
                    block_up_buf = b''

                # 上行包自动篡改逻辑：如果配置了自动篡改，修改数据包内容
                if (
                        len(Agent_Sockets[sock_client]["automodify_up"]["list"]) > 0  # 有篡改配置
                        and sock_server == Agent_Sockets[sock_client]["automodify_up"]["server"]  # 匹配目标服务器
                        and sock_port == Agent_Sockets[sock_client]["automodify_up"]["port"]  # 匹配目标端口
                        and sock_client == Agent_Sockets[sock_client]["automodify_up"]["client"]  # 匹配客户端
                ):
                    # 调用篡改器修改上行数据
                    buf = Agent_Sockets[sock_client]["modifier"].modify_up_data(buf)
                    if len(buf) == 0:  # 篡改后为空，跳过转发
                        continue

                # 数据包捕获逻辑：如果开启捕获，存储数据包信息
                if Agent_Sockets[sock_client]["capture"] and (
                        sock_server in Agent_Sockets[sock_client]["processing_server"] or
                        len(Agent_Sockets[sock_client]["processing_server"]) == 0) and (
                        sock_port in Agent_Sockets[sock_client]["processing_port"] or
                        len(Agent_Sockets[sock_client]["processing_port"]) == 0):
                    # 构造数据包元信息（供前端显示）
                    jsonobj = {
                        "client": sock_client,
                        "time": time.time(),
                        "ip": sock_server,
                        "port": sock_port,
                        "protocol": "TCP",
                        "datatype": 'up',  # 上行标识
                        "size": len(buf)
                    }
                    # 调用解析器存储数据包（解析+保存到datalist）
                    Agent_Sockets[sock_client]["translater"].storedata(jsonobj, buf)

                # 转发修改后的数据包到目标服务器
                if remote.send(buf) < 0:
                    break

            # 2. 处理服务器→客户端（下行）数据
            if remote in r:
                try:
                    # 读取服务器返回的数据包（最大65536字节）
                    buf = remote.recv(65536)
                    if not buf:  # 服务器关闭连接
                        break
                except socket.error as e:  # 网络错误
                    break

                # 下行包自动篡改逻辑：如果配置了自动篡改，修改数据包内容
                if (
                        len(Agent_Sockets[sock_client]["automodify_down"]["list"]) > 0  # 有篡改配置
                        and sock_server == Agent_Sockets[sock_client]["automodify_down"]["server"]  # 匹配目标服务器
                        and sock_port == Agent_Sockets[sock_client]["automodify_down"]["port"]  # 匹配目标端口
                        and sock_client == Agent_Sockets[sock_client]["automodify_down"]["client"]  # 匹配客户端
                ):
                    # 调用篡改器修改下行数据
                    buf = Agent_Sockets[sock_client]["modifier"].modify_down_data(buf)
                    if len(buf) == 0:  # 篡改后为空，跳过转发
                        continue

                # 数据包捕获逻辑：如果开启捕获，存储数据包信息
                if Agent_Sockets[sock_client]["capture"] and (
                        sock_server in Agent_Sockets[sock_client]["processing_server"] or
                        len(Agent_Sockets[sock_client]["processing_server"]) == 0) and (
                        sock_port in Agent_Sockets[sock_client]["processing_port"] or
                        len(Agent_Sockets[sock_client]["processing_port"]) == 0):
                    # 构造数据包元信息（供前端显示）
                    jsonobj = {
                        "client": sock_client,
                        "time": time.time(),
                        "ip": sock_server,
                        "port": sock_port,
                        "protocol": "TCP",
                        "datatype": 'down',  # 下行标识
                        "size": len(buf)
                    }
                    # 调用解析器存储数据包（解析+保存到datalist）
                    Agent_Sockets[sock_client]["translater"].storedata(jsonobj, buf)

                # 转发修改后的数据包到客户端
                if sock.send(buf) < 0:
                    break

        # 连接关闭：清理Agent_Sockets中的socket映射
        if sock_client in Agent_Sockets:
            if sock_server in Agent_Sockets[sock_client]["server"]:
                if sock_port in Agent_Sockets[sock_client]["server"][sock_server]["sockets"]:
                    del Agent_Sockets[sock_client]["server"][sock_server]["sockets"][sock_port]
                    # 如果该服务器下无活跃端口，删除服务器条目
                if len(Agent_Sockets[sock_client]["server"][sock_server]["sockets"]) == 0:
                    del Agent_Sockets[sock_client]["server"][sock_server]

        # 关闭socket连接
        if not remote == None:
            remote.close()
            remote = None
        if not sock == None:
            sock.close()
            sock = None

        # 更新全局连接数
        Connect_Count -= 1

    # Socks5协议握手处理（核心入口方法）
    def handle(self):
        sock = None
        remote = None
        try:
            # 获取客户端连接socket
            sock = self.connection

            # 1. Socks5版本协商（RFC1928）
            sock.recv(262)  # 读取客户端的版本+认证方法请求
            sock.send(b'\x05\x00')  # 响应：Socks5 + 无需认证

            # 2. Socks5请求解析（目标地址+端口）
            data = self.rfile.read(4)  # 读取请求头（版本+命令+保留+地址类型）
            mode = data[1]  # 命令：1=TCP连接，2=UDP关联
            addrtype = data[3]  # 地址类型：1=IPv4，3=域名，4=IPv6

            # 解析目标地址
            if addrtype == 1:  # IPv4地址
                addr = socket.inet_ntoa(self.rfile.read(4))
            elif addrtype == 3:  # 域名地址
                addr = self.rfile.read(sock.recv(1)[0])  # 先读域名长度，再读域名

            # 解析目标端口（大端序）
            port = struct.unpack('>H', self.rfile.read(2))

            # 初始化响应包：默认成功
            reply = b'\x05\x00\x00\x01'

            try:
                if mode == 1:  # 处理TCP连接请求
                    # 创建到目标服务器的TCP连接
                    remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    remote.connect((addr, port[0]))
                else:
                    # 不支持的命令：返回"Command not supported"
                    reply = b'\x05\x07\x00\x01'

                # 构造响应包：添加本地绑定的地址+端口
                local = remote.getsockname()
                reply += socket.inet_aton(local[0]) + struct.pack(">H", local[1])
            except socket.error:
                # 连接失败：返回"Connection refused"
                reply = b'\x05\x05\x00\x01\x00\x00\x00\x00\x00\x00'

            # 发送Socks5响应包给客户端
            sock.send(reply)

            # 3. 数据转发：仅当握手成功时启动
            if reply[1] == 0:  # 响应码0=成功
                if mode == 1:  # TCP连接：启动数据转发+处理逻辑
                    self.handle_tcp(sock, remote)
        except socket.error:
            # 异常处理：关闭socket连接
            if not remote == None:
                remote.close()
                remote = None
            if not sock == None:
                sock.close()
                sock = None
        except IndexError:
            # 忽略索引异常（避免程序崩溃）
            pass


# 全局变量：Socks5代理服务器实例
agent_server = None


# Socks5代理服务器线程类（后台运行）
class agentThread(threading.Thread):
    def __init__(self, name):
        threading.Thread.__init__(self)
        self.name = name  # 线程名称

    def run(self):
        # 全局服务器实例
        global agent_server
        # 获取代理端口（优先从环境变量读取，默认7000）
        agent_port = os.getenv("WebAgentPort")
        if agent_port is None:
            agent_port = 7000
        # 创建多线程TCPServer实例（绑定所有地址+指定端口）
        agent_server = ThreadingTCPServer(('', int(agent_port)), Socks5Server)
        print('Socket5 agent port: %s' % agent_port)
        # 启动服务器（永久运行，直到手动停止）
        agent_server.serve_forever()


# 启动Socks5代理服务器线程
thread2 = agentThread("agent-thread")
thread2.start()