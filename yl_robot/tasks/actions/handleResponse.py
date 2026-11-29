# -*- coding: utf-8 -*-
# 导入请求-响应映射字典（用于匹配请求包对应的响应包）
from .reqResDic import REQ_TO_RES
# 导入数据包处理函数字典及专用处理函数：
# HANDLES：通用数据包处理函数映射
# CatchFish_Special_DeadSync：捕鱼游戏特殊鱼死亡同步处理
# common_delete_fish_id：通用删除鱼ID处理
# set_fish_leave_time：设置鱼存活时间
from .handles import HANDLES, CatchFish_Special_DeadSync, common_delete_fish_id, set_fish_leave_time
# 导入json模块，用于解析数据包中的JSON内容
import json
# 导入时间模块，用于计算响应耗时
import time
# 导入datetime模块，用于记录错误日志的时间戳
from datetime import datetime

"""
服务器响应数据包处理核心类
功能说明：
1. 匹配请求包与响应包的对应关系（处理请求-响应配对）
2. 针对不同类型（大厅/配置服/游戏服）的数据包进行差异化处理
3. 处理超时请求，记录超时异常并上报压测数据
4. 处理错误码响应和活动通用响应，记录异常信息
5. 执行捕鱼游戏专属的鱼数据维护逻辑
"""


class handleResponse():
    # 初始化方法，接收player对象（存储玩家连接、数据包队列、压测配置等核心信息）
    def __init__(self, player):
        self.player = player

    """
    判断响应包是否匹配请求包
    参数：
        sendpacket：发送的请求数据包对象
        recvpacket：接收的响应数据包对象
    返回：
        bool：True=匹配成功，False=不匹配
    """

    def is_response(self, sendpacket, recvpacket):
        # 获取请求包和响应包的名称（协议名）
        sendpacket_name = sendpacket.getname()
        recvpacket_name = recvpacket.getname()

        # 场景1：响应包为错误码响应（Error_ErrorCodeRes）
        if recvpacket_name == "Error_ErrorCodeRes":
            # 检查响应包是否包含请求协议名字段
            if recvpacket.obj.HasField("protoName"):
                # 验证请求包是否在映射表中，且响应包的protoName匹配请求包的预期响应
                if sendpacket_name in REQ_TO_RES and recvpacket.obj.protoName in REQ_TO_RES[sendpacket_name]:
                    return True

        # 场景2：活动通用请求/响应（ActivityNew_ActGeneralReq/Res）的特殊匹配逻辑
        if recvpacket_name == "ActivityNew_ActGeneralRes" and sendpacket_name == "ActivityNew_ActGeneralReq":
            # 解析请求包的JSON内容
            send_obj = json.loads(sendpacket.obj.content)
            # 响应包内容非空时才进行匹配
            if len(recvpacket.obj.content) > 0:
                # 优先通过actmsgcode字段匹配（有该字段时）
                if sendpacket.obj.HasField("actmsgcode") and recvpacket.obj.HasField("actmsgcode"):
                    if sendpacket.obj.actmsgcode == recvpacket.obj.actmsgcode:
                        return True
                    else:
                        return False
                # 无actmsgcode时，通过JSON内容中的字段匹配
                else:
                    recv_obj = json.loads(recvpacket.obj.content)
                    # 先匹配mainType（主类型）
                    if send_obj.get("mainType") == recv_obj.get("mainType"):
                        # mainType=2时，需额外匹配actId和type
                        if send_obj.get("mainType") == 2 and send_obj.get("actId") == recv_obj.get(
                                "actId") and send_obj.get("type") == recv_obj.get("type"):
                            return True
                        # mainType≠2时，仅匹配mainType即可
                        elif send_obj.get("mainType") != 2:
                            return True
                        else:
                            return False
                    else:
                        return False
            else:
                return False

        # 场景3：通用匹配逻辑（请求包在映射表中，且响应包名等于映射表中的预期响应名）
        if sendpacket_name in REQ_TO_RES and recvpacket_name == REQ_TO_RES[sendpacket_name]:
            return True

        # 所有场景都不匹配时返回False
        return False

    """
    生成大厅请求包的唯一标识名（处理ActivityNew_ActGeneralReq的多场景适配）
    参数：
        sendpacket_name：原始请求包名
        sendpacket：请求数据包对象
    返回：
        str：带场景标识的请求包名（用于压测数据上报）
    """

    def get_hall_sendpacketname(self, sendpacket_name, sendpacket):
        # 非活动通用请求，直接返回原包名
        if sendpacket_name != "ActivityNew_ActGeneralReq":
            return sendpacket_name
        # 活动通用请求，生成带标识的包名
        else:
            # 有actmsgcode字段时，替换前缀生成唯一标识
            if sendpacket.obj.HasField("actmsgcode"):
                return sendpacket.obj.actmsgcode.replace("msg", "ActivityNew_ActGeneralReq")
            # 无actmsgcode时，解析JSON内容生成标识
            else:
                send_obj = json.loads(sendpacket.obj.content)
                if send_obj.get("mainType") == 1:
                    return "ActivityNew_ActGeneralReq_1_0_0"
                elif send_obj.get("mainType") == 3:
                    return "ActivityNew_ActGeneralReq_3_0_0"
                elif send_obj.get("mainType") == 4:
                    return "ActivityNew_ActGeneralReq_4_0_0"
                elif send_obj.get("mainType") == 5:
                    return "ActivityNew_ActGeneralReq_5_0_0"
                elif send_obj.get("mainType") == 2:
                    # mainType=2时，拼接actId和type生成唯一标识
                    return "ActivityNew_ActGeneralReq_2_" + str(send_obj.get("actId")) + "_" + str(send_obj.get("type"))
                else:
                    return sendpacket_name

    """
    处理响应数据包的核心方法
    参数：
        packetlist：待处理的响应数据包列表
        type：数据包所属类型（hall/ config_server/ game）
        time_perf：当前高精度时间（用于计算响应耗时）
    """

    def run(self, packetlist, type, time_perf):
        # 遍历所有待处理的响应数据包
        for packet in packetlist:
            # 获取当前数据包的协议名
            packet_name = packet.getname()

            # 1. 执行通用数据包处理函数（如果有注册的处理函数）
            if packet_name in HANDLES:
                HANDLES[packet_name](self.player, packet)

            # 2. 处理捕鱼游戏特殊死亡同步包（排除通用鱼死亡同步）
            if packet_name.startswith("CatchFish_") and packet_name.endswith(
                    "DeadSync") and packet_name != "CatchFish_FishDeadSync":
                CatchFish_Special_DeadSync(self.player, packet)

            # 3. 设置捕鱼游戏中每条鱼的存活时间（固定30秒）
            if packet_name.startswith("CatchFish_"):
                set_fish_leave_time(self.player)

            # 以下为注释的通用删除鱼ID逻辑（保留代码，按需启用）
            # # 新增通用匹配死亡包删除鱼id
            # if (packet_name.startswith("CatchFish_") and "Sync" in packet_name and "MsgSync" not in packet_name
            #     and packet_name != "CatchFish_FishBornSync" and packet_name != "CatchFish_FirePowerMsgSync"
            #     and packet_name != "CatchFish_PacketMessageSync"
            # ):
            #     common_delete_fish_id(self.player, packet_name, packet)

            # if packet_name.startswith("CatchFish_") and packet_name.endswith("DeadSync") and packet_name not in ["CatchFish_FishBornSync", "CatchFish_FirePowerMsgSync", "CatchFish_PacketMessageSync"]:
            #     common_delete_fish_id(self.player, packet_name, packet)

            # ==================== 按数据包类型处理请求-响应配对及超时 ====================
            # 场景1：大厅服务器响应（type=hall）
            if type == "hall":
                # 遍历大厅待匹配的请求包队列
                for index, value in enumerate(self.player[
                                                  "hall_sendpackets"]):  # 队列元素格式：[(sendpacket_name,sendpacket,"hall",time.time(), time.perf_counter(),exception)]
                    # 匹配请求包与响应包
                    if self.is_response(value[1], packet):
                        # 压测模式下，上报请求响应数据（耗时、长度等）
                        if self.player.loadtest():
                            request_meta = {
                                "request_type": value[2],  # 请求类型（hall）
                                "name": self.get_hall_sendpacketname(value[0], value[1]),  # 带标识的请求包名
                                "start_time": value[3],  # 请求发送时间（time.time()）
                                "response_length": packet.buf_length,  # 响应包长度
                                "response": None,  # 响应内容（暂存None）
                                "context": {},  # 上下文（空）
                                "exception": None,  # 异常（无）
                                "response_time": round((time_perf - value[4]) * 1000)  # 响应耗时（毫秒）
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                            # 若当前响应包匹配等待中的请求包，更新等待包为响应包
                        if self.player["hall_waitpacket"] is value[1]:
                            self.player["hall_waitpacket"] = packet
                        # 从待匹配队列中移除已匹配的请求包
                        self.player["hall_sendpackets"].pop(index)
                        break
                # 处理大厅请求包超时（超过20秒未收到响应）
                for index, value in enumerate(self.player["hall_sendpackets"]):
                    if (time_perf - value[4]) > 20:
                        # 压测模式下，上报超时异常数据
                        if self.player.loadtest():
                            request_meta = {
                                "request_type": value[2],
                                "name": self.get_hall_sendpacketname(value[0], value[1]),
                                "start_time": value[3],
                                "response_length": 0,
                                "response": None,
                                "context": {},
                                "exception": Exception(
                                    value[0] + " response time out! " + value[1].getjsonstringnoindent()),  # 超时异常信息
                                "response_time": round((time_perf - value[4]) * 1000)
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                        # 从队列中移除超时请求包
                        self.player["hall_sendpackets"].pop(index)

            # 场景2：配置服务器响应（type=config_server）
            elif type == "config_server":
                # 遍历配置服务器待匹配的请求包队列
                for index, value in enumerate(self.player[
                                                  "config_server_sendpackets"]):  # 队列元素格式：[(sendpacket_name,sendpacket,"game",time.time(), time.perf_counter(),exception)]
                    # 匹配请求包与响应包
                    if self.is_response(value[1], packet):
                        # 压测模式下上报响应数据
                        if self.player.loadtest():
                            request_meta = {
                                "request_type": value[2],
                                "name": self.get_hall_sendpacketname(value[0], value[1]),
                                "start_time": value[3],
                                "response_length": packet.buf_length,
                                "response": None,
                                "context": {},
                                "exception": None,
                                "response_time": round((time_perf - value[4]) * 1000)
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                        # 更新等待包为响应包
                        if self.player["config_server_waitpacket"] is value[1]:
                            self.player["config_server_waitpacket"] = packet
                        # 移除已匹配的请求包
                        self.player["config_server_sendpackets"].pop(index)
                        break
                # 处理配置服务器请求包超时（20秒）
                for index, value in enumerate(self.player["config_server_sendpackets"]):
                    if (time_perf - value[4]) > 20:
                        if self.player.loadtest():
                            request_meta = {
                                "request_type": value[2],
                                "name": self.get_hall_sendpacketname(value[0], value[1]),
                                "start_time": value[3],
                                "response_length": 0,
                                "response": None,
                                "context": {},
                                "exception": Exception(
                                    value[0] + " response time out! " + value[1].getjsonstringnoindent()),
                                "response_time": round((time_perf - value[4]) * 1000)
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                        self.player["config_server_sendpackets"].pop(index)

            # 场景3：游戏服务器响应（type=game）
            else:
                # 遍历游戏服务器待匹配的请求包队列
                for index, value in enumerate(self.player[
                                                  "game_sendpackets"]):  # 队列元素格式：[(sendpacket_name,sendpacket,"game",time.time(), time.perf_counter(),exception)]
                    # 匹配请求包与响应包
                    if self.is_response(value[1], packet):
                        # 压测模式下上报响应数据
                        if self.player.loadtest():
                            request_meta = {
                                "request_type": value[2],
                                "name": self.get_hall_sendpacketname(value[0], value[1]),
                                "start_time": value[3],
                                "response_length": packet.buf_length,
                                "response": None,
                                "context": {},
                                "exception": None,
                                "response_time": round((time_perf - value[4]) * 1000)
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                        # 更新等待包为响应包
                        if self.player["game_waitpacket"] is value[1]:
                            self.player["game_waitpacket"] = packet
                        # 移除已匹配的请求包
                        self.player["game_sendpackets"].pop(index)
                        break
                # 处理游戏服务器请求包超时（20秒）
                for index, value in enumerate(self.player["game_sendpackets"]):
                    if (time_perf - value[4]) > 20:
                        if self.player.loadtest():
                            request_meta = {
                                "request_type": value[2],
                                "name": self.get_hall_sendpacketname(value[0], value[1]),
                                "start_time": value[3],
                                "response_length": 0,
                                "response": None,
                                "context": {},
                                "exception": Exception(
                                    value[0] + " response time out! " + value[1].getjsonstringnoindent()),
                                "response_time": round((time_perf - value[4]) * 1000)
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                        self.player["game_sendpackets"].pop(index)

            # ==================== 特殊响应包处理 ====================
            # 场景1：错误码响应包（Error_ErrorCodeRes）
            if packet_name == "Error_ErrorCodeRes":
                if self.player.loadtest():
                    # 错误码10001时，添加时间戳和用户ID到错误信息
                    if packet.obj.code == 10001:
                        err_mes = "Error_ErrorCodeRes uid: " + str(self.player[
                                                                       "uid"]) + f" {datetime.now():%Y-%m-%d %H:%M:%S} " + packet.getjsonstringnoindent()
                    else:
                        err_mes = "Error_ErrorCodeRes uid: " + packet.getjsonstringnoindent()
                    # 上报错误码响应的压测数据
                    request_meta = {
                        "request_type": "Error_" + str(packet.obj.protoName) + "_" + str(packet.obj.code),  # 错误类型标识
                        "name": packet.obj.msg,  # 错误信息
                        "start_time": time.time(),  # 当前时间
                        "response_length": packet.buf_length,  # 错误包长度
                        "response": None,
                        "context": {},
                        "exception": Exception(err_mes),  # 错误异常对象
                        "response_time": 0  # 响应耗时（0）
                    }
                    self.player['locust_env'].events.request.fire(**request_meta)

            # 场景2：活动通用响应包（ActivityNew_ActGeneralRes）
            if packet_name == "ActivityNew_ActGeneralRes":
                # 响应内容非空时处理
                if len(packet.obj.content) > 0:
                    recv_obj = json.loads(packet.obj.content)
                    # 无mainType字段表示响应异常
                    if "mainType" not in recv_obj:  # error code
                        # 存在错误码且非0时，上报活动错误数据
                        if "err" in recv_obj and "code" in recv_obj["err"] and recv_obj["err"][
                            "code"] != 0 and self.player.loadtest():
                            request_meta = {
                                "request_type": "ActErr_" + str(packet.obj.actmsgcode) + "-" + str(
                                    recv_obj["err"]["code"]),  # 活动错误标识
                                "name": recv_obj["err"]["msg"],  # 错误信息
                                "start_time": time.time(),  # 当前时间
                                "response_length": packet.buf_length,  # 响应包长度
                                "response": None,
                                "context": {},
                                "exception": Exception(
                                    "ActivityNew_ActGeneralRes Error " + packet.getjsonstringnoindent()),  # 异常信息
                                "response_time": 0
                            }
                            self.player['locust_env'].events.request.fire(**request_meta)
                # 响应内容为空时，上报空内容异常
                else:
                    if self.player.loadtest():
                        request_meta = {
                            "request_type": "ReqError",
                            "name": "ActivityNew_ActGeneralRes",
                            "start_time": time.time(),
                            "response_length": packet.buf_length,
                            "response": None,
                            "context": {},
                            "exception": Exception("ActivityNew_ActGeneralReq Content empty! " + str(
                                self.player["uid"]) + packet.getjsonstringnoindent()),
                            "response_time": 0
                        }
                        self.player['locust_env'].events.request.fire(**request_meta)