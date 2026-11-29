# -*- coding: utf-8 -*-
# 导入gevent库，用于实现协程异步IO
import gevent
from gevent import socket  # 导入gevent的异步socket，替代标准库socket实现非阻塞网络通信
from venv import logger  # 导入日志模块（注意：此处venv可能为自定义日志模块，非标准库）
from tasks.actions import utils  # 导入自定义工具模块
from tasks.actions.utils import gen_aes_key_and_iv  # 导入生成AES密钥和初始化向量(IV)的工具函数

"""
连接配置服务器核心类
功能说明：
1. 与配置服务器建立TCP连接
2. 可选进行AES加密密钥协商
3. 循环发送配置文件同步请求数据包
4. 发送完成后自动断开连接
"""


class connectConfigServerAndsendPacketAndWaitRes():
    # 初始化方法，接收player对象（包含客户端核心状态、连接信息、协程句柄等）
    def __init__(self, player):
        self.player = player  # 保存player对象，用于操作客户端状态和发送/接收数据包

    def run(self, ip, port=4600, config_server_ase_status=False, num=3, fileName='md5list',
            fileMd5='c5519efc625e9ea25357acfbc03a498c'):
        # 端口默认值4600（配置服务器常规端口）
        # 非压测模式下，打印连接日志（便于调试）
        if not self.player.loadtest():
            self.player.log('ConnectTo config_server_socket ,IP: %s port:%d' % (ip, port))

        # 初始化/重置配置服务器Socket连接
        if self.player['config_server_socket'] == None:
            # 若未创建Socket，新建TCP Socket（AF_INET=IPv4，SOCK_STREAM=TCP）
            self.player['config_server_socket'] = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        else:
            # 若已有Socket，先关闭旧连接再重建（避免连接复用问题）
            self.player['config_server_socket'].close()
            self.player['config_server_socket'] = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        try:
            # 尝试与配置服务器建立TCP连接
            self.player['config_server_socket'].connect((ip, port))
            gevent.sleep(1)  # 协程休眠1秒，等待连接完全建立（避免发包过早）
        except Exception as e:
            # 连接失败时记录错误日志（包含IP、端口、用户ID、异常信息）
            logger.error(f"config_server_socket Error：ip:{ip}, port:{port}, user:{self.player['uid']}, Ssr:{e}")

        # 启动配置服务器收包协程（异步接收服务器响应，避免主线程阻塞）
        self.player["receive_config_server_greenlet"] = gevent.spawn(utils.recConfigServerCoroutine, self.player)

        # 判断是否启用AES加密（config_server_ase_status为笔误，应为aes，保留原拼写）
        if config_server_ase_status:
            # 生成RSA加密的AES密钥和IV，并保存到player对象中
            self.player["config_server_rsa_encrypted"]['rsa_key'], self.player["config_server_rsa_encrypted"][
                'aes_key'], self.player["config_server_rsa_encrypted"]['aes_iv'] = gen_aes_key_and_iv()
            # 发送RSA密钥交换请求数据包（用于后续AES加密通信）
            self.player.sendPacketAndWaitRes(
                "Common_RsaExchangeKeyReq",  # 数据包类型：RSA密钥交换请求
                {"key": self.player["config_server_rsa_encrypted"]['rsa_key']},  # 数据包内容：加密后的AES密钥
                False,  # 是否阻塞等待响应：否（异步处理）
                'config_server'  # 指定发送目标：配置服务器
            )
            gevent.sleep(1)  # 休眠1秒，等待密钥交换完成

        ''' 循环发送配置文件同步请求数据包 '''
        # 按指定次数（默认3次）发送配置文件同步请求
        for _ in range(num):
            self.player.sendPacketAndWaitRes(
                "DownLoad_SyncConfigFileReq",  # 数据包类型：配置文件同步请求
                {"fileName": fileName, "fileMd5": fileMd5},  # 数据包内容：文件名+文件MD5值
                False,  # 是否阻塞等待响应：否
                "config_server"  # 指定发送目标：配置服务器
            )

        ''' 发送完成后断开与配置服务器的连接 '''
        quit_configServer(self.player).run()  # 调用断开连接类的run方法


"""
断开配置服务器连接核心类
功能说明：
1. 停止配置服务器相关协程（收包、心跳）
2. 销毁协程句柄，释放资源
3. 关闭TCP Socket连接，重置连接状态
"""


class quit_configServer():
    # 初始化方法，接收player对象
    def __init__(self, player):
        self.player = player

    '''
    以下为player对象中与配置服务器相关的核心状态说明：
        self.__data["config_server_socket"] = None  # 配置服务器socket连接句柄
        self.__data["config_server_inputbuf"] = b''  # 配置服务器输入缓冲区（接收数据暂存）
        self.__data["config_server_sendpackets"] = []  # 配置服务器待发送数据包队列
        self.__data["config_server_waitpacket"] = None  # 配置服务器等待响应的数据包
        self.__data["heartbeat_config_server_on"] = True  # 配置服务器心跳开关
        self.__data["heartbeat_config_server_greenlet"] = None  # 配置服务器心跳协程句柄
        self.__data["receive_config_server_on"] = True  # 配置服务器收包开关
        self.__data["receive_config_server_greenlet"] = None  # 配置服务器收包协程句柄
    '''

    def run(self):
        # 第一步：关闭配置服务器协程开关（通知协程退出循环）
        self.player["receive_config_server_on"] = False  # 关闭收包协程开关
        self.player["heartbeat_config_server_on"] = False  # 关闭心跳协程开关

        # 第二步：强制终止协程并释放句柄（确保协程完全退出）
        # 终止收包协程
        if self.player["receive_config_server_greenlet"] is not None:
            self.player["receive_config_server_greenlet"].kill()  # 杀死协程
            self.player["receive_config_server_greenlet"] = None  # 重置句柄为None
        # 终止心跳协程
        if self.player["heartbeat_config_server_greenlet"] is not None:
            self.player["heartbeat_config_server_greenlet"].kill()  # 杀死协程
            self.player["heartbeat_config_server_greenlet"] = None  # 重置句柄为None

        gevent.sleep(0)  # 触发gevent协程切换，确保协程终止操作生效

        # 第三步：关闭Socket连接并重置状态（释放网络资源）
        if self.player['config_server_socket'] is not None:
            self.player['config_server_socket'].close()  # 关闭TCP连接
            self.player['config_server_socket'] = None  # 重置Socket句柄为None