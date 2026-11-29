# -*- coding: UTF-8 -*-
import json
import binascii
import time
import copy
import codecs
import os
import sys
import gevent  # 协程库：用于异步发送协议包/模糊测试
from projects import undefine  # 未定义项目的协议解析模块
import fuzz  # 模糊测试工具模块
import random

# ====================== 项目初始化配置 ======================
# 从环境变量获取当前测试项目（默认捕鱼大咖）
security_project = os.getenv('SecurityProject')
if security_project is None or security_project == 'bydk':
    from projects import bydk

    # 项目名称映射（用于前端显示）
    Project_Name = {'undefine': '未定义项目', 'bydk': '捕鱼大咖'}
    # 项目模块映射（用于协议解析）
    Project_Module = {'undefine': undefine, 'bydk': bydk}
elif security_project == 'yldr':
    from projects import yldr

    Project_Name = {'undefine': '未定义项目', 'yldr': '鱼乐达人'}
    Project_Module = {'undefine': undefine, 'yldr': yldr}
elif security_project == 'lele':
    from projects import lele

    Project_Name = {'undefine': '未定义项目', 'lele': '乐乐捕鱼'}
    Project_Module = {'undefine': undefine, 'lele': lele}
elif security_project == 'p8':
    from projects import p8

    Project_Name = {'undefine': '未定义项目', 'p8': '皇冠斗地主'}
    Project_Module = {'undefine': undefine, 'p8': p8}
elif security_project == '007':
    from projects import p007

    Project_Name = {'undefine': '未定义项目', 'p007': '007'}
    Project_Module = {'undefine': undefine, 'p007': p007}

# ====================== 全局数据结构定义 ======================
# Agent_Sockets：保存所有代理连接及截包配置（核心全局变量）
# 结构说明：
# {
#     "客户端IP": {
#         "server": {"服务器IP":{"sockets":{端口: Socks5Server对象}}},  # 代理服务器连接
#         "project": "undefine",      # 协议解析项目名（undefine时仅保存字节流）
#         "capture": False,           # 是否开启协议捕获
#         "capture_starttime": 0,     # 捕获开始时间戳
#         "capture_filepath": "",     # 捕获协议文件路径
#         "processing_server": [],    # 操作的服务器IP列表（空=所有）
#         "processing_port": [],      # 操作的服务器端口列表（空=所有）
#         "datalist_index": 0,        # 捕获协议索引
#         "datalist": {},             # 捕获协议列表
#         "hidelist_index": 0,        # 隐藏协议索引
#         "hidelist": {},             # 隐藏协议列表
#         "sendedlist_index": 0,      # 已发送协议索引
#         "sendedlist": {},           # 已发送协议列表
#         "automodify_up": {},        # 自动篡改上行协议配置
#         "automodify_down": {},      # 自动篡改下行协议配置
#         "automodify_index": 0,      # 自动篡改协议索引
#         "automodify_list": {},      # 自动篡改协议列表
#         "block_up": False,          # 是否拦截上行包
#         "save_packets": False,      # 是否保存协议到本地文件
#         "save_proto_bytes": False,  # 是否保存protobuf二进制流
#         "translater": Translater对象 # 协议处理器实例
#     }
# }
Agent_Sockets = {}

# User_Selected：保存网站用户选择的客户端/服务器/项目配置
# 结构说明：
# {
#     "用户IP": {
#         "client": "客户端IP",    # 选中的客户端IP
#         "server": ["服务器IP"],  # 选中的服务器IP列表（空=所有）
#         "project": "undefine",   # 选中的解析项目
#         "port": []               # 选中的端口列表（空=所有）
#     }
# }
User_Selected = {}


# ====================== 错误包处理类 ======================
# 功能：处理无法解析的协议包（字节流形式存储）
class ErrorPacket(object):
    def __init__(self, buf):
        self.id = 0  # 包ID（固定为0）
        self.buf = buf  # 原始字节流
        self.hex_buf = ''  # 十六进制格式化字符串
        # 将字节流转换为带空格分隔的十六进制字符串
        h_buf = binascii.hexlify(buf).decode()
        j = 0
        str2 = ''
        for i in range(2, len(h_buf) + 2, 2):
            str2 += h_buf[j:i] + ' '
            j = i
        self.hex_buf = str2

    def getid(self):
        """获取包ID（固定返回0）"""
        return self.id

    def getname(self):
        """获取包名称（固定返回Error）"""
        return 'Error'

    def getjsonstring(self):
        """获取JSON格式的包详情（原始字符串+十六进制）"""
        return self.buf.decode("utf-8",
                               "ignore") + "\n----------------------------------------------------------------------------------------------------------------------------\n" + self.hex_buf

    def getstreamfromjsonstring(self, json_string):
        """从JSON字符串还原字节流"""
        inbuf = json_string.decode("utf-8", "ignore").split(
            "----------------------------------------------------------------------------------------------------------------------------")
        if len(inbuf) >= 2:
            sendbuf = inbuf[1][1:].replace(' ', '')  # 去除空格
            sendbuf = binascii.unhexlify(sendbuf)  # 十六进制转字节
        else:
            sendbuf = ''
        return sendbuf


# ====================== 工具函数 ======================
def update_nested_dict(target_dict, update_dict):
    """递归更新嵌套字典（用于协议篡改）"""
    for k, v in update_dict.items():
        if isinstance(v, dict) and k in target_dict:
            update_nested_dict(target_dict[k], v)
        else:
            target_dict[k] = v


# ====================== 自动篡改器类 ======================
# 功能：实时篡改上行/下行协议包（根据预设规则）
class Automodifier(object):
    def __init__(self, client):
        self.client = client  # 客户端IP
        self.databuf_up = b''  # 上行数据缓冲区
        self.databuf_down = b''  # 下行数据缓冲区

    def modify_up_data(self, buf):
        """篡改上行协议数据（客户端→服务器）"""
        self.databuf_up += buf
        sendbuf = self.databuf_up
        need_modify = False
        packet_json = {}

        # 解析上行协议包
        try:
            (packets, self.databuf_up) = Project_Module[Agent_Sockets[self.client]["project"]].getpackets_c2s(
                self.databuf_up)
        except:
            self.databuf_up = b''
            return sendbuf

        # 无完整包，返回空
        if len(sendbuf) == len(self.databuf_up):
            return b''

        # 检查是否需要篡改
        for onepacket in packets:
            packetname = Project_Module[Agent_Sockets[self.client]["project"]].getname(onepacket)
            for index in Agent_Sockets[self.client]["automodify_up"]["list"]:
                if packetname == Agent_Sockets[self.client]["automodify_list"][index]['json']['name']:
                    need_modify = True
                    packet_json[onepacket] = Agent_Sockets[self.client]["automodify_list"][index]['detail']
                    break

        # 执行篡改
        if need_modify:
            sendbuf = b''
            for onepacket in packets:
                if onepacket in packet_json:
                    # 解析原始协议JSON
                    target_dict = json.loads(onepacket.getjsonstring())
                    # 解析篡改规则
                    update_dict = json.loads(packet_json[onepacket].decode("utf-8", "ignore"))
                    if update_dict:  # 非空则篡改，空则丢弃
                        update_nested_dict(target_dict, update_dict)
                        target_bytes = json.dumps(target_dict).encode('utf-8')
                        sendbuf += Project_Module[Agent_Sockets[self.client]["project"]].getstreamfromjsonstring_c2s(
                            target_bytes, onepacket)
                else:
                    # 无需篡改，直接序列化
                    sendbuf += Project_Module[Agent_Sockets[self.client]["project"]].getstream_c2s(onepacket)
        else:
            # 无需篡改，截断缓冲区数据
            sendbuf = sendbuf if len(self.databuf_up) == 0 else sendbuf[:-len(self.databuf_up)]
        return sendbuf

    def modify_down_data(self, buf):
        """篡改下行协议数据（服务器→客户端）"""
        self.databuf_down += buf
        sendbuf = self.databuf_down
        need_modify = False
        packet_json = {}

        # 解析下行协议包
        try:
            (packets, self.databuf_down) = Project_Module[Agent_Sockets[self.client]["project"]].getpackets_s2c(
                self.databuf_down)
        except:
            self.databuf_down = b''
            return sendbuf

        # 无完整包，返回空
        if len(sendbuf) == len(self.databuf_down):
            return b''

        # 检查是否需要篡改
        for onepacket in packets:
            packetname = Project_Module[Agent_Sockets[self.client]["project"]].getname(onepacket)
            for index in Agent_Sockets[self.client]["automodify_down"]["list"]:
                if packetname == Agent_Sockets[self.client]["automodify_list"][index]['json']['name']:
                    need_modify = True
                    packet_json[onepacket] = Agent_Sockets[self.client]["automodify_list"][index]['detail']
                    break

        # 执行篡改
        if need_modify:
            sendbuf = b''
            for onepacket in packets:
                if onepacket in packet_json:
                    # 解析原始协议JSON
                    target_dict = json.loads(onepacket.getjsonstring())
                    # 解析篡改规则
                    update_dict = json.loads(packet_json[onepacket].decode("utf-8", "ignore"))
                    if update_dict:  # 非空则篡改，空则丢弃
                        update_nested_dict(target_dict, update_dict)
                        target_bytes = json.dumps(target_dict).encode('utf-8')
                        sendbuf += Project_Module[Agent_Sockets[self.client]["project"]].getstreamfromjsonstring_s2c(
                            target_bytes, onepacket)
                else:
                    # 无需篡改，直接序列化
                    sendbuf += Project_Module[Agent_Sockets[self.client]["project"]].getstream_s2c(onepacket)
        else:
            # 无需篡改，截断缓冲区数据
            sendbuf = sendbuf if len(self.databuf_down) == 0 else sendbuf[:-len(self.databuf_down)]
        return sendbuf


# ====================== 协议处理器核心类 ======================
# 功能：协议捕获、存储、发送、篡改、模糊测试等核心操作
class Translater(object):
    def __init__(self, client):
        self.client = client  # 客户端IP
        self.databuf_up = b''  # 上行数据缓冲区
        self.databuf_down = b''  # 下行数据缓冲区
        self.store_file = None  # 协议存储文件句柄
        self.store_file_name = ""  # 协议存储文件名
        self.start_send_fuzz = False  # 是否开启模糊测试发送
        self.fuzz_greenlet = None  # 模糊测试协程对象

    def getpacketdetailstring(self, sel_index, sel_type):
        """获取选中协议包的详情字符串
        参数：
            sel_index - 选中的索引
            sel_type - 类型：1=捕获的 2=自动篡改的 3=隐藏的 4=已发送的 5=预发送的
        """
        details = ''
        if sel_index != 0 and sel_type == 1:
            if sel_index in Agent_Sockets[self.client]["datalist"]:
                details = Agent_Sockets[self.client]["datalist"][sel_index]['detail']
        if sel_index != 0 and sel_type == 2:
            if sel_index in Agent_Sockets[self.client]["automodify_list"]:
                details = Agent_Sockets[self.client]["automodify_list"][sel_index]['detail']
        if sel_index != 0 and sel_type == 3:
            if sel_index in Agent_Sockets[self.client]["hidelist"]:
                details = Agent_Sockets[self.client]["hidelist"][sel_index]['detail']
        if sel_index != 0 and sel_type == 4:
            if sel_index in Agent_Sockets[self.client]["sendedlist"]:
                details = Agent_Sockets[self.client]["sendedlist"][sel_index]['detail']
        if sel_index != 0 and sel_type == 5:
            if sel_index in Agent_Sockets[self.client]["sendplanlist"]:
                details = Agent_Sockets[self.client]["sendplanlist"][sel_index]['detail']
        return details

    def storedata(self, jsonobj, buf):
        """存储捕获的协议数据（解析+保存）
        参数：
            jsonobj - 协议元数据（类型/端口/IP/时间等）
            buf - 原始字节流
        """
        # 判断上行/下行
        is_c2s = False
        if jsonobj['datatype'] == 'up':
            is_c2s = True
            self.databuf_up += buf
        else:
            self.databuf_down += buf

        # 判断是否需要保存到文件
        is_store_file = False
        if Agent_Sockets[self.client]["save_packets"]:
            is_store_file = True

        # 判断是否需要保存protobuf二进制流
        is_store_proto_bytes = False
        if Agent_Sockets[self.client]["save_proto_bytes"]:
            is_store_proto_bytes = True

        packets = []

        # 解析协议包
        try:
            if is_c2s:
                (packets, self.databuf_up) = Project_Module[Agent_Sockets[self.client]["project"]].getpackets_c2s(
                    self.databuf_up)
            else:
                (packets, self.databuf_down) = Project_Module[Agent_Sockets[self.client]["project"]].getpackets_s2c(
                    self.databuf_down)
        except:
            # 解析失败，创建ErrorPacket
            if is_c2s:
                packets = [ErrorPacket(self.databuf_up)]
                self.databuf_up = b''
            else:
                packets = [ErrorPacket(self.databuf_down)]
                self.databuf_down = b''

        # 处理每个解析后的协议包
        for onepacket in packets:
            # 生成唯一索引
            Agent_Sockets[self.client]["datalist_index"] += 1
            datalist_index = Agent_Sockets[self.client]["datalist_index"]
            # 获取包ID和名称
            packetid = Project_Module[Agent_Sockets[self.client]["project"]].getid(onepacket)
            packetname = Project_Module[Agent_Sockets[self.client]["project"]].getname(onepacket)

            # 获取包详情JSON
            if isinstance(onepacket, ErrorPacket):
                detail_json = onepacket.getjsonstring()
            else:
                detail_json = Project_Module[Agent_Sockets[self.client]["project"]].getjsonstring(onepacket)

            # 检查是否需要隐藏
            ishide = False
            for key in Agent_Sockets[self.client]["hidelist"]:
                if packetname == Agent_Sockets[self.client]["hidelist"][key]['json']['name']:
                    ishide = True
                    break

            # 保存到捕获列表
            Agent_Sockets[self.client]["datalist"][datalist_index] = {
                'json': {
                    'index': datalist_index,
                    'id': packetid,
                    'protocol': jsonobj['protocol'],
                    'port': int(jsonobj['port']),
                    'ip': jsonobj['ip'],
                    'type': jsonobj['datatype'],
                    'size': jsonobj['size'],
                    'name': packetname,
                    'time': time.strftime("%H:%M:%S", time.localtime(jsonobj['time']))
                },
                'packet': onepacket,
                'is_hide': ishide,
                'detail': detail_json
            }

            # 保存到文件（仅解析成功的包）
            if is_store_file and not isinstance(onepacket, ErrorPacket):
                packobj = json.loads(detail_json)
                if is_store_proto_bytes and hasattr(onepacket, 'proto_bytes'):
                    # 包含protobuf二进制流
                    write_obj = {
                        'index': datalist_index,
                        'type': jsonobj['datatype'],
                        'size': jsonobj['size'],
                        'id': packetid,
                        'name': packetname,
                        'time': time.strftime("%H:%M:%S", time.localtime(jsonobj['time'])),
                        'timestamp': jsonobj['time'],
                        'packet': packobj,
                        'proto_bytes': str(binascii.hexlify(onepacket.proto_bytes), encoding='utf-8')
                    }
                else:
                    # 仅保存JSON数据
                    write_obj = {
                        'index': datalist_index,
                        'type': jsonobj['datatype'],
                        'size': jsonobj['size'],
                        'id': packetid,
                        'name': packetname,
                        'time': time.strftime("%H:%M:%S", time.localtime(jsonobj['time'])),
                        'timestamp': jsonobj['time'],
                        'packet': packobj
                    }
                self.write_file(write_obj)

    def senddata(self, json_data, sel_index, sel_type):
        """发送指定的协议包（单次发送）
        参数：
            json_data - 篡改后的JSON数据
            sel_index - 选中的索引
            sel_type - 类型（1=捕获的）
        """
        if sel_index != 0 and sel_type == 1 and sel_index in Agent_Sockets[self.client]["datalist"]:
            packet = Agent_Sockets[self.client]["datalist"][sel_index]['packet']
            # 还原字节流
            if isinstance(packet, ErrorPacket):
                stream = packet.getstreamfromjsonstring(json_data)
            else:
                if Agent_Sockets[self.client]["datalist"][sel_index]['json']['type'] == 'up':
                    stream = Project_Module[Agent_Sockets[self.client]["project"]].getstreamfromjsonstring_c2s(
                        json_data, packet)
                else:
                    stream = Project_Module[Agent_Sockets[self.client]["project"]].getstreamfromjsonstring_s2c(
                        json_data, packet)

            # 获取目标服务器信息
            server_ip = Agent_Sockets[self.client]["datalist"][sel_index]['json']['ip']
            port = Agent_Sockets[self.client]["datalist"][sel_index]['json']['port']

            # 发送数据包
            if server_ip in Agent_Sockets[self.client]["server"] and port in \
                    Agent_Sockets[self.client]["server"][server_ip]["sockets"]:
                if Agent_Sockets[self.client]["datalist"][sel_index]['json']['type'] == 'up':
                    res = Agent_Sockets[self.client]["server"][server_ip]["sockets"][port].send_packet(stream)
                else:
                    res = Agent_Sockets[self.client]["server"][server_ip]["sockets"][port].send_client_packet(stream)

                # 发送成功，记录到已发送列表
                if res == True:
                    Agent_Sockets[self.client]["sendedlist_index"] += 1
                    sendedlistindex = Agent_Sockets[self.client]["sendedlist_index"]
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex] = copy.deepcopy(
                        Agent_Sockets[self.client]["datalist"][sel_index])
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['json']['index'] = sendedlistindex
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['detail'] = json_data
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['json']['time'] = time.strftime(
                        "%H:%M:%S", time.localtime())

    def senddata_n(self, json_data, sel_index, sel_type, send_time, send_count):
        """多次发送协议包（异步协程）
        参数：
            send_time - 总发送时间（秒）
            send_count - 发送次数
        """
        gevent.spawn(self.senddata_n_coroutine, json_data, sel_index, sel_type, send_time, send_count)

    def autosendfuzz(self, sel_index, sel_type):
        """启动自动模糊测试（持续发送篡改后的协议包）"""
        if sel_index != 0 and sel_type == 1 and sel_index in Agent_Sockets[self.client]["datalist"] and \
                Agent_Sockets[self.client]["datalist"][sel_index]['json']['type'] == 'up':
            # 停止之前的模糊测试
            if self.fuzz_greenlet is not None:
                self.start_send_fuzz = False
                gevent.sleep(1.2)
                self.fuzz_greenlet.kill()
                self.fuzz_greenlet = None
            # 启动新的模糊测试
            self.start_send_fuzz = True
            packet = copy.deepcopy(Agent_Sockets[self.client]["datalist"][sel_index])
            self.fuzz_greenlet = gevent.spawn(self.sendfuzzcoroutine, packet)

    def senddata_n_coroutine(self, json_data, sel_index, sel_type, send_time, send_count):
        """多次发送协程函数"""
        if send_count <= 0:
            return
        # 计算发送间隔
        interval = send_time / send_count
        for _ in range(send_count):
            gevent.sleep(interval)
            self.senddata(json_data, sel_index, sel_type)

    def sendfuzzcoroutine(self, packet):
        """模糊测试协程函数（核心模糊逻辑）"""
        while self.start_send_fuzz:
            gevent.sleep(1.1)  # 发送间隔
            test_packet = copy.deepcopy(packet)
            new_packet = test_packet['packet']

            # 针对特定协议的特殊模糊处理
            if new_packet.getname() == "ActivityNew_ActGeneralReq":
                if random.randint(1, 5) < 5:
                    # JSON格式内容模糊
                    content_obj = json.loads(new_packet.obj.content)
                    content_obj = fuzz.generate_fuzz_json(content_obj)
                    new_packet.obj.content = json.dumps(content_obj)
                else:
                    # Protobuf格式内容模糊
                    fuzz.change_protobuf_fields(new_packet.obj)
            else:
                # 通用Protobuf模糊
                fuzz.change_protobuf_fields(new_packet.obj)

            # 序列化模糊后的协议包
            stream = Project_Module[Agent_Sockets[self.client]["project"]].getstream_c2s(new_packet)

            # 发送模糊包
            server_ip = packet['json']['ip']
            port = packet['json']['port']
            if server_ip in Agent_Sockets[self.client]["server"] and port in \
                    Agent_Sockets[self.client]["server"][server_ip]["sockets"]:
                Agent_Sockets[self.client]["server"][server_ip]["sockets"][port].send_packet(stream)
                # 记录到已发送列表
                Agent_Sockets[self.client]["sendedlist_index"] += 1
                sendedlistindex = Agent_Sockets[self.client]["sendedlist_index"]
                Agent_Sockets[self.client]["sendedlist"][sendedlistindex] = test_packet
                Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['json']['index'] = sendedlistindex
                Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['detail'] = new_packet.getjsonstring()
                Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['json']['time'] = time.strftime("%H:%M:%S",
                                                                                                          time.localtime())

    def stopsendfuzz(self):
        """停止模糊测试"""
        self.start_send_fuzz = False
        if self.fuzz_greenlet is not None:
            gevent.sleep(1.2)
            self.fuzz_greenlet.kill()
            self.fuzz_greenlet = None

    def write_file(self, jsonobj):
        """将协议数据写入文件（JSON格式）"""
        if self.store_file == None:
            # 创建存储目录
            cur_dir = os.path.dirname(os.path.realpath(sys.argv[0]))
            save_folder = cur_dir + os.sep + 'download'
            if not os.path.exists(save_folder):
                os.mkdir(save_folder)
            # 生成文件名（项目_时间戳.json）
            filepath = save_folder + os.sep + Agent_Sockets[self.client]["project"] + '_' + time.strftime(
                "%Y_%m_%d_%H_%M_%S", time.localtime(time.time())) + '.json'
            self.store_file_name = filepath
            Agent_Sockets[self.client]["capture_filepath"] = filepath
            # 打开文件（UTF-8编码）
            self.store_file = codecs.open(filepath, "w+", encoding='utf-8')
            self.store_file.write('[\n')  # JSON数组开始
        # 写入单个协议对象
        self.store_file.write(json.dumps(jsonobj, ensure_ascii=False, sort_keys=False) + ',\n')

    def stop_write_file(self):
        """结束文件写入（修正JSON格式）"""
        if not self.store_file == None:
            # 移动到文件末尾，删除最后一个逗号
            self.store_file.seek(0, 2)
            end_position = self.store_file.tell()
            self.store_file.seek(end_position - 2)
            self.store_file.truncate()
            # 写入JSON数组结束符
            self.store_file.write('\n]')
            self.store_file.flush()
            self.store_file.close()
            self.store_file = None

    def automodify(self, json_data, sel_index, sel_type):
        """添加自动篡改规则"""
        if sel_index != 0 and sel_type == 1 and sel_index in Agent_Sockets[self.client]["datalist"]:
            # 生成自动篡改索引
            Agent_Sockets[self.client]["automodify_index"] += 1
            automodifyindex = Agent_Sockets[self.client]["automodify_index"]
            # 复制协议数据到自动篡改列表
            Agent_Sockets[self.client]["automodify_list"][automodifyindex] = copy.deepcopy(
                Agent_Sockets[self.client]["datalist"][sel_index])
            Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['index'] = automodifyindex
            Agent_Sockets[self.client]["automodify_list"][automodifyindex]['detail'] = json_data
            Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['time'] = time.strftime("%H:%M:%S",
                                                                                                           time.localtime())

            # 区分上行/下行篡改配置
            if Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['type'] == 'up':
                Agent_Sockets[self.client]["automodify_up"]["list"].append(automodifyindex)
                Agent_Sockets[self.client]["automodify_up"]["server"] = \
                Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['ip']
                Agent_Sockets[self.client]["automodify_up"]["client"] = self.client
                Agent_Sockets[self.client]["automodify_up"]["port"] = \
                Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['port']
            else:
                Agent_Sockets[self.client]["automodify_down"]["list"].append(automodifyindex)
                Agent_Sockets[self.client]["automodify_down"]["server"] = \
                Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['ip']
                Agent_Sockets[self.client]["automodify_down"]["client"] = self.client
                Agent_Sockets[self.client]["automodify_down"]["port"] = \
                Agent_Sockets[self.client]["automodify_list"][automodifyindex]['json']['port']

    def sendplan_add(self, json_data, sel_index, sel_type, wait_millisecond):
        """添加预发送计划（延迟发送）"""
        if sel_index != 0 and sel_type == 1 and sel_index in Agent_Sockets[self.client]["datalist"]:
            Agent_Sockets[self.client]["sendplanlist_index"] += 1
            sendplanlist_index = Agent_Sockets[self.client]["sendplanlist_index"]
            Agent_Sockets[self.client]["sendplanlist"][sendplanlist_index] = copy.deepcopy(
                Agent_Sockets[self.client]["datalist"][sel_index])
            Agent_Sockets[self.client]["sendplanlist"][sendplanlist_index]['json']['index'] = sendplanlist_index
            Agent_Sockets[self.client]["sendplanlist"][sendplanlist_index]['detail'] = json_data
            Agent_Sockets[self.client]["sendplanlist"][sendplanlist_index]['json']['time'] = time.strftime("%H:%M:%S",
                                                                                                           time.localtime())
            Agent_Sockets[self.client]["sendplanlist"][sendplanlist_index]['json'][
                'wait_millisecond'] = wait_millisecond

    def update_automodify_data(self, json_data, sel_index, sel_type):
        """更新自动篡改规则"""
        if sel_index != 0 and sel_type == 2 and sel_index in Agent_Sockets[self.client]["automodify_list"]:
            Agent_Sockets[self.client]["automodify_list"][sel_index]['detail'] = json_data

    def clear_automodify_data(self):
        """清空所有自动篡改规则"""
        Agent_Sockets[self.client]["automodify_up"] = {"server": "", "client": "", "port": 0, "list": []}
        Agent_Sockets[self.client]["automodify_down"] = {"server": "", "client": "", "port": 0, "list": []}
        Agent_Sockets[self.client]["automodify_index"] = 0
        Agent_Sockets[self.client]["automodify_list"] = {}

    def cleardata(self):
        """清空捕获的协议列表"""
        Agent_Sockets[self.client]["datalist_index"] = 0
        Agent_Sockets[self.client]["datalist"] = {}

    def clearhidedata(self):
        """清空隐藏协议列表（恢复显示）"""
        for index in Agent_Sockets[self.client]["hidelist"].keys():
            packet_name = Agent_Sockets[self.client]["hidelist"][index]['json']['name']
            for key in Agent_Sockets[self.client]["datalist"]:
                if Agent_Sockets[self.client]["datalist"][key]['json']['name'] == packet_name:
                    Agent_Sockets[self.client]["datalist"][key]['is_hide'] = False
        Agent_Sockets[self.client]["hidelist"] = {}
        Agent_Sockets[self.client]["hidelist_index"] = 0

    def clear_sended_data(self):
        """清空已发送协议列表"""
        Agent_Sockets[self.client]["sendedlist_index"] = 0
        Agent_Sockets[self.client]["sendedlist"] = {}

    def clear_sendplan_data(self):
        """清空预发送计划列表"""
        Agent_Sockets[self.client]["sendplanlist_index"] = 0
        Agent_Sockets[self.client]["sendplanlist"] = {}

    def hidedata(self, index):
        """隐藏指定协议（前端不显示）"""
        if index in Agent_Sockets[self.client]["datalist"]:
            packet_name = Agent_Sockets[self.client]["datalist"][index]['json']['name']
            Agent_Sockets[self.client]["hidelist_index"] += 1
            Agent_Sockets[self.client]["hidelist"][Agent_Sockets[self.client]["hidelist_index"]] = copy.deepcopy(
                Agent_Sockets[self.client]["datalist"][index])
            Agent_Sockets[self.client]["hidelist"][Agent_Sockets[self.client]["hidelist_index"]]['json']['index'] = \
            Agent_Sockets[self.client]["hidelist_index"]
            Agent_Sockets[self.client]["hidelist"][Agent_Sockets[self.client]["hidelist_index"]]['json'][
                'time'] = time.strftime("%H:%M:%S", time.localtime())
            # 标记所有同名协议为隐藏
            for key in Agent_Sockets[self.client]["datalist"]:
                if Agent_Sockets[self.client]["datalist"][key]['json']['name'] == packet_name:
                    Agent_Sockets[self.client]["datalist"][key]['is_hide'] = True

    def unhidedata(self, index):
        """取消隐藏指定协议"""
        if index in Agent_Sockets[self.client]["hidelist"]:
            packet_name = Agent_Sockets[self.client]["hidelist"][index]['json']['name']
            del Agent_Sockets[self.client]["hidelist"][index]
            # 恢复所有同名协议显示
            for key in Agent_Sockets[self.client]["datalist"]:
                if Agent_Sockets[self.client]["datalist"][key]['json']['name'] == packet_name:
                    Agent_Sockets[self.client]["datalist"][key]['is_hide'] = False

    def delete_sendplan(self, index):
        """删除预发送计划"""
        if index in Agent_Sockets[self.client]["sendplanlist"]:
            del Agent_Sockets[self.client]["sendplanlist"][index]

    def update_sendplan_data(self, json_data, sel_index, sel_type):
        """更新预发送计划的协议数据"""
        if sel_index != 0 and sel_type == 5 and sel_index in Agent_Sockets[self.client]["sendplanlist"]:
            Agent_Sockets[self.client]["sendplanlist"][sel_index]['detail'] = json_data

    def sendplan_sendall(self):
        """执行所有预发送计划（异步）"""
        gevent.spawn(self.sendplan_sendall_coroutine)

    def sendplan_sendall_coroutine(self):
        """预发送计划执行协程"""
        for item in Agent_Sockets[self.client]["sendplanlist"].values():
            packet = item['packet']
            # 还原字节流
            if isinstance(packet, ErrorPacket):
                stream = packet.getstreamfromjsonstring(item['detail'])
            else:
                if item['json']['type'] == 'up':
                    stream = Project_Module[Agent_Sockets[self.client]["project"]].getstreamfromjsonstring_c2s(
                        item['detail'], packet)
                else:
                    stream = Project_Module[Agent_Sockets[self.client]["project"]].getstreamfromjsonstring_s2c(
                        item['detail'], packet)

            # 发送数据包
            server_ip = item['json']['ip']
            port = item['json']['port']
            if server_ip in Agent_Sockets[self.client]["server"] and port in \
                    Agent_Sockets[self.client]["server"][server_ip]["sockets"]:
                if item['json']['type'] == 'up':
                    res = Agent_Sockets[self.client]["server"][server_ip]["sockets"][port].send_packet(stream)
                else:
                    res = Agent_Sockets[self.client]["server"][server_ip]["sockets"][port].send_client_packet(stream)

                # 记录到已发送列表
                if res == True:
                    Agent_Sockets[self.client]["sendedlist_index"] += 1
                    sendedlistindex = Agent_Sockets[self.client]["sendedlist_index"]
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex] = copy.deepcopy(item)
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['json']['index'] = sendedlistindex
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['detail'] = item['detail']
                    Agent_Sockets[self.client]["sendedlist"][sendedlistindex]['json']['time'] = time.strftime(
                        "%H:%M:%S", time.localtime())

                # 延迟等待（按预发送计划配置）
                if item['json']['wait_millisecond'] > 0:
                    gevent.sleep(item['json']['wait_millisecond'] / 1000.0)