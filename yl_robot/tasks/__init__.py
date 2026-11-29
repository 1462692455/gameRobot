# -*- coding: utf-8 -*-
"""
tasks包初始化文件
功能说明：
1. 统一导入包内核心模块/函数/类，对外提供简洁的访问接口
2. 通过__all__列表明确指定包的公有接口，控制from tasks import *的导入范围
3. 整合登录、闲置、回放、退出、重连、配置服交互等所有核心任务
"""

# 导入子模块：动作相关核心模块（包含服务器连接、数据包发送等逻辑）
from . import actions
# 导入子模块：操作记录相关模块（存储/解析客户端交互日志）
from . import records

# 导入核心任务函数/类：登录服务器
from .login import login
# 导入核心任务函数/类：客户端闲置状态处理（无操作时的心跳/保活）
from .idle import idle
# 导入核心任务函数/类：操作步骤回放（根据记录的步骤还原客户端行为）
from .playback import playback
# 导入核心任务函数/类：退出服务器（通用断开连接逻辑）
from .quit_server import quit_server
# 导入核心任务函数/类：退出游戏服务器（断开游戏连接）
from .quit_game import quit_game
# 导入核心任务函数/类：退出大厅服务器（断开大厅连接）
from .quit_hall import quit_hall
# 导入核心任务函数/类：重连大厅服务器（大厅连接断开后自动重连）
from .reconnect_hall import reconnect_hall

# 导入不同类型的回放任务（适配不同业务场景的操作回放）
from .playbackType1 import playbackType1  # 回放类型1：基础通用场景
from .playbackType2 import playbackType2  # 回放类型2：活动专属场景
from .playbackType3 import playbackType3  # 回放类型3：游戏房间场景
from .playbackType4 import playbackType4  # 回放类型4：高并发压测场景

# 导入hhy专属回放任务（适配"hhy"业务线的不同场景）
from .playbackhhy1 import playbackhhy1    # hhy回放类型1：基础场景
from .playbackhhy2 import playbackhhy2    # hhy回放类型2：活动场景
from .playbackhhy3 import playbackhhy3    # hhy回放类型3：游戏场景
from .playbackhhy4 import playbackhhy4    # hhy回放类型4：压测场景

# 添加配置服相关类的导入（配置服务器连接/断开核心类）
from .actions.connectConfigServerAndsendPacketAndWaitRes import connectConfigServerAndsendPacketAndWaitRes  # 连接配置服并发送数据包
from .actions.connectConfigServerAndsendPacketAndWaitRes import quit_configServer  # 断开配置服连接

# __all__列表：定义tasks包对外暴露的公有接口
# 仅以下名称可通过from tasks import *导入，隐藏内部实现细节
__all__ = [
    "actions",  # 动作核心模块
    "login",    # 登录任务
    "idle",     # 闲置处理任务
    "records",  # 记录模块
    "playback", # 通用回放任务
    "quit_server",  # 通用退出服务器任务
    "quit_game",    # 退出游戏服务器任务
    "quit_hall",    # 退出大厅服务器任务
    "reconnect_hall",# 重连大厅服务器任务
    # 通用回放类型（1-4）
    "playbackType1",
    "playbackType2",
    "playbackType3",
    "playbackType4",
    # hhy业务线专属回放类型（1-4）
    "playbackhhy1",
    "playbackhhy2",
    "playbackhhy3",
    "playbackhhy4",
    # 配置服务器交互类
    "connectConfigServerAndsendPacketAndWaitRes",  # 连接配置服并发包
    "quit_configServer"  # 断开配置服连接
]