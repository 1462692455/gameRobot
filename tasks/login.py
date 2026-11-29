# -*- coding: utf-8 -*-
# 导入gevent协程库，用于启动心跳、收包等异步协程
import gevent
# 导入动作工具模块（包含协程、加密、心跳等通用工具）
from .actions import utils
# 从工具模块导入生成AES密钥和初始化向量(IV)的函数（用于RSA+AES加密协商）
from .actions.utils import gen_aes_key_and_iv

"""
大厅服务器登录核心类
功能说明：
1. 完成客户端与大厅服务器的连接、加密协商、登录/注册流程
2. 支持新旧两套加密方式（通过is_rsa_aes_switch控制）
3. 自动处理"账号不存在"场景，触发注册流程后重新登录
4. 登录成功后自动获取天神活动信息
"""


class login():
    # 初始化方法，接收player对象（存储玩家账号、连接、配置等核心信息）
    def __init__(self, player):
        self.player = player

    # is_rsa_aes_switch：True 走新加密（RSA+AES），False 走旧加密方式
    def run(self, account, ip, port, clientDateVersion=20251023, clientVersion='1.0.67.19',
            is_rsa_aes_switch=False):  # return True=登录成功，False=登录失败
        # 1. 初始化登录基础信息
        self.player["account"] = account  # 保存登录账号到player对象
        self.player["hall_ip"] = ip  # 保存大厅服务器IP
        self.player["hall_port"] = port  # 保存大厅服务器端口

        # 2. 建立与大厅服务器的连接（TCP/WebSocket，根据player配置自动选择）
        self.player.connectHall(ip, port)

        # 3. 启动大厅服务器收包协程（异步接收服务器下发的数据包）
        self.player["receive_hall_greenlet"] = gevent.spawn(utils.recHallCoroutine, self.player)

        # 4. 设置大厅加密开关状态（控制是否启用RSA+AES加密）
        self.player['hall_ase_status'] = is_rsa_aes_switch

        # 5. 加密协商流程（启用新加密时执行）
        if is_rsa_aes_switch:
            # 生成RSA加密的AES密钥、IV，并保存到player对象的hall_rsa_encrypted字段
            self.player["hall_rsa_encrypted"]['rsa_key'], self.player["hall_rsa_encrypted"]['aes_key'], \
                self.player["hall_rsa_encrypted"]['aes_iv'] = gen_aes_key_and_iv()

            # 发送RSA密钥交换请求，阻塞等待响应（确保加密协商完成）
            self.player.sendPacketAndWaitRes(
                "Common_RsaExchangeKeyReq",  # 数据包类型：RSA密钥交换请求
                {
                    "key": self.player["hall_rsa_encrypted"]['rsa_key']  # 加密后的AES密钥
                }
            )

        # 6. 启动大厅服务器心跳协程（维持连接，防止被服务器踢下线）
        self.player["heartbeat_greenlet"] = gevent.spawn(utils.heartbeatCoroutine, self.player)

        # 7. 初始化设备ID（固定值，适配测试环境）
        self.player['deviceid'] = '00000000-0000-0000-0000-000000000000'

        # 8. 发送登录请求，阻塞等待响应
        res = self.player.sendPacketAndWaitRes(
            "Login_LoginReq",  # 数据包类型：登录请求
            {
                "name": self.player["account"],  # 登录账号
                "password": self.player["password"],  # 登录密码
                "deviceId": self.player['deviceid'],  # 设备ID
                "platformId": "android",  # 平台ID：安卓
                "channel": "ylianyunnubia_dev",  # 渠道：云努比亚开发环境
                "channelTag": "ylianyunnubia_dev",  # 渠道标签：云努比亚开发环境
                "tdid": self.player['deviceid'],  # 设备唯一标识（复用deviceid）
                "clientVersion": clientVersion,  # 客户端版本号
                "force": 0,  # 是否强制登录：否
                "systemVersion": "13",  # 系统版本：Android 13
                "oldSystemVersion": "13",  # 旧系统版本（兼容字段）
                "gpu": "Mali-G57",  # 设备GPU型号
                "ua": "Dalvik/2.1.0 (Linux; U; Android 13; ZTE W201DS Build/TP1A.220624.014)",  # User-Agent
                "model": "ZTE W201DS",  # 设备型号
                "oaid": "",  # OAID（空值，测试环境）
                "anzhuoId": "d6893fac337a2b59",  # 安卓ID（固定值）
                "imei": "",  # IMEI（空值，测试环境）
                "deviceLevel": "1",  # 设备等级：1
                "phone": "ZTE",  # 手机品牌：中兴
                "sysName": "android",  # 系统名称：安卓
                "guiyinV2": 1,  # 归隐版本V2：启用
                "artVersion": 5,  # 艺术版本：5
                "goldBonusVersion": 2,  # 金币奖励版本：2
                "goldReduce": 1,  # 金币衰减：启用
                "chkgoldbig": 1,  # 大额金币检测：启用
                "trillionVersion": 2,  # 万亿分版本：2
                "manualGetVipAwardVer": 1,  # 手动领取VIP奖励版本：1
                "clientDateVersion": clientDateVersion  # 客户端配置日期版本
            }
        )

        # 9. 处理"账号不存在"场景（自动注册后重新登录）
        if res is not None and res.getname() == "Error_ErrorCodeRes" and res.obj.msg == "账号不存在":
            # 9.1 发送注册请求
            res = self.player.sendPacketAndWaitRes(
                "Login_RegistReq",  # 数据包类型：注册请求
                {
                    "name": self.player["account"],  # 注册账号
                    "password": self.player["password"],  # 注册密码
                    "deviceId": "yldrdnd1730194259712813",  # 注册设备ID（固定值）
                    "platformId": "android",  # 平台ID：安卓
                    "channel": "ylianyunnubia_dev",  # 渠道：云努比亚开发环境
                    "channelTag": "ylianyunnubia_dev",  # 渠道标签：云努比亚开发环境
                    "tdid": "yldrdnd1733579035177226",  # 注册TDID（固定值）
                    "clientVersion": clientVersion,  # 客户端版本号
                    "oaid": "",  # OAID（空值）
                    "anzhuoId": "d6893fac337a2b59",  # 安卓ID（固定值）
                    "imei": "",  # IMEI（空值）
                    "systemVersion": "13",  # 系统版本：Android 13
                    "oldSystemVersion": "13",  # 旧系统版本（兼容字段）
                    "gpu": "Mali-G57",  # GPU型号
                    "ua": "Dalvik/2.1.0 (Linux; U; Android 13; ZTE W201DS Build/TP1A.220624.014)",  # User-Agent
                    "model": "ZTE W201DS",  # 设备型号
                    "idfv": "",  # iOS设备标识（空值）
                    "idfa": "",  # iOS广告标识（空值）
                    "deviceLevel": "2",  # 设备等级：2
                    "phone": "ZTE",  # 手机品牌：中兴
                    "sysName": "android",  # 系统名称：安卓
                    "guiyinV2": 1  # 归隐版本V2：启用
                }
            )

            # 9.2 检查注册结果
            if res is None or res.getname() == "Error_ErrorCodeRes":
                return False  # 注册失败，返回登录失败
            elif res.getname() == "Login_RegistRes":
                # 9.3 注册成功后，重新发送登录请求
                res = self.player.sendPacketAndWaitRes(
                    "Login_LoginReq",  # 数据包类型：登录请求
                    {
                        "name": self.player["account"],  # 登录账号
                        "password": self.player["password"],  # 登录密码
                        "deviceId": "yldrdnd1730194259712813",  # 设备ID（注册用ID）
                        "platformId": "android",  # 平台ID：安卓
                        "channel": "ylianyunnubia_dev",  # 渠道：云努比亚开发环境
                        "channelTag": "ylianyunnubia_dev",  # 渠道标签：云努比亚开发环境
                        "tdid": "yldrdnd1733579035177226",  # TDID（注册用ID）
                        "clientVersion": clientVersion,  # 客户端版本号
                        "force": 0,  # 是否强制登录：否
                        "systemVersion": "13",  # 系统版本：Android 13
                        "oldSystemVersion": "13",  # 旧系统版本（兼容字段）
                        "gpu": "Mali-G57",  # GPU型号
                        "ua": "Dalvik/2.1.0 (Linux; U; Android 13; ZTE W201DS Build/TP1A.220624.014)",  # User-Agent
                        "model": "ZTE W201DS",  # 设备型号
                        "oaid": "",  # OAID（空值）
                        "anzhuoId": "d6893fac337a2b59",  # 安卓ID（固定值）
                        "imei": "",  # IMEI（空值）
                        "deviceLevel": "1",  # 设备等级：1
                        "phone": "ZTE",  # 手机品牌：中兴
                        "sysName": "android",  # 系统名称：安卓
                        "guiyinV2": 1,  # 归隐版本V2：启用
                        "artVersion": 5,  # 艺术版本：5
                        "goldBonusVersion": 2,  # 金币奖励版本：2
                        "goldReduce": 1,  # 金币衰减：启用
                        "chkgoldbig": 1,  # 大额金币检测：启用
                        "trillionVersion": 2,  # 万亿分版本：2
                        "manualGetVipAwardVer": 1,  # 手动领取VIP奖励版本：1
                        "clientDateVersion": clientDateVersion  # 客户端配置日期版本
                    }
                )
                # 9.4 检查重新登录结果
                if res is None or res.getname() != "Login_LoginRes":
                    return False  # 重新登录失败，返回False

        # 10. 检查首次登录结果（非注册场景）
        elif res is None or res.getname() != "Login_LoginRes":
            return False  # 登录失败，返回False

        # 11. 登录成功后，获取天神活动信息（非阻塞发送）
        self.player.sendPacket(
            "ActivityNew_ActGeneralReq",  # 数据包类型：活动通用请求
            {
                "content": "{\"mainType\":2,\"actId\":1312,\"type\":3,\"ver\":5}",  # 活动参数：天神活动（1312）详情查询
                "actmsgcode": "msg_2_1312_3"  # 活动消息码（用于匹配响应）
            }
        )

        # 12. 登录流程全部完成，返回成功
        return True