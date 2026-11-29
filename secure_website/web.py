# encoding: utf-8
import json
import os
import time
import socket
import agent  # Socks5代理服务模块
import signal  # 信号处理（用于优雅关闭服务）
import subprocess  # 子进程调用（重启服务）
from flask import Flask, make_response, request, render_template, send_file, jsonify
from flask_bootstrap import Bootstrap  # Flask前端模板扩展
from gevent import pywsgi  # Gevent WSGI服务器（高并发支持）

# 导入核心数据结构和常量
from translater import Agent_Sockets, User_Selected, Project_Name

# ====================== Flask应用初始化 ======================
app = Flask(__name__)
app.debug = True  # 调试模式（生产环境需关闭）
app.root_path = os.path.dirname(os.path.abspath(__file__))  # 设置应用根路径

# 初始化Bootstrap（前端样式）
bootstrap = Bootstrap(app)


# ====================== 全局响应处理 ======================
@app.after_request
def add_header(response):
    """添加安全响应头，防止MIME类型嗅探"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


# ====================== 过滤配置接口 ======================
@app.route('/filters')
def filters():
    """获取可用的客户端-服务器过滤列表
    返回格式：["客户端IP", "客户端IP->服务器IP", ...]
    """
    filterlist = []
    for client in Agent_Sockets:
        filterlist.append(client)
        for server in Agent_Sockets[client]["server"]:
            filterlist.append(client + "->" + server)
    response = make_response(json.dumps(filterlist))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/set_filters', methods=['POST'])
def set_filters():
    """设置客户端-服务器过滤规则
    参数：filters - 过滤字符串（如"10.101.6.214"或"10.101.6.214->192.168.1.85"）
    """
    user_ip = request.remote_addr  # 获取用户IP
    filter = request.form['filters']
    flist = filter.split("->")

    # 客户端+服务器过滤
    if len(flist) == 2:
        if user_ip in User_Selected:
            User_Selected[user_ip]["client"] = flist[0]
            User_Selected[user_ip]["server"] = [flist[1]]
        else:
            User_Selected[user_ip] = {
                "client": flist[0],
                "server": [flist[1]],
                "project": "",
                "port": []
            }
    # 仅客户端过滤
    if len(flist) == 1:
        if user_ip in User_Selected:
            User_Selected[user_ip]["client"] = flist[0]
            User_Selected[user_ip]["server"] = []
        else:
            User_Selected[user_ip] = {
                "client": flist[0],
                "server": [],
                "project": "",
                "port": []
            }

    # 返回设置结果
    response = make_response(json.dumps(
        {"clientip": User_Selected[user_ip]["client"], "serverip": json.dumps(User_Selected[user_ip]["server"])}))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 项目配置接口 ======================
@app.route('/projects')
def projects():
    """获取支持的测试项目列表
    返回格式：[["项目标识", "项目名称"], ...]
    """
    projectlist = []
    for key in Project_Name.keys():
        projectlist.append([key, Project_Name[key]])
    response = make_response(json.dumps(projectlist))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/set_project', methods=['POST'])
def set_project():
    """设置当前测试项目
    参数：project - 项目标识（如bydk/yldr/lele等）
    """
    user_ip = request.remote_addr
    project = request.form['project']
    if user_ip in User_Selected:
        User_Selected[user_ip]["project"] = project
    else:
        User_Selected[user_ip] = {
            "client": "",
            "server": [],
            "project": project,
            "port": []
        }
    project_name = Project_Name[project]
    response = make_response(json.dumps({"projectname": project_name}))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 端口配置接口 ======================
@app.route('/ports')
def ports():
    """获取已连接的服务器端口列表
    返回格式：["端口1", "端口2", ..., "all"]
    """
    portlist = []
    for client in Agent_Sockets:
        for server in Agent_Sockets[client]["server"]:
            for port in Agent_Sockets[client]["server"][server]["sockets"]:
                if port not in portlist:
                    portlist.append(str(port))
    portlist.append("all")  # 增加"全部端口"选项
    response = make_response(json.dumps(portlist))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/set_port', methods=['POST'])
def set_port():
    """设置服务器端口过滤规则
    参数：port - 端口号或"all"
    """
    user_ip = request.remote_addr
    port = request.form['port']
    if user_ip in User_Selected:
        if port == "all":
            User_Selected[user_ip]["port"] = []  # 空列表表示所有端口
        else:
            User_Selected[user_ip]["port"] = [int(port)]
    else:
        if port == "all":
            User_Selected[user_ip] = {
                "client": "",
                "server": [],
                "project": "",
                "port": []
            }
        else:
            User_Selected[user_ip] = {
                "client": "",
                "server": [],
                "project": "",
                "port": [int(port)]
            }
    response = make_response(json.dumps({"ports": str(User_Selected[user_ip]["port"])}))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 首页接口 ======================
@app.route('/')
def index():
    """渲染前端主页面，传递用户当前配置"""
    user_ip = request.remote_addr
    pro_name = ""
    client_ip = ""
    server_ip = []

    # 初始化用户配置（首次访问）
    if user_ip not in User_Selected:
        User_Selected[user_ip] = {
            "client": "",
            "server": [],
            "project": "",
            "port": []
        }
        pro_name = ""
    else:
        # 获取已选项目名称
        if User_Selected[user_ip]["project"] in Project_Name:
            pro_name = Project_Name[User_Selected[user_ip]["project"]]
        else:
            pro_name = ""

    # 获取用户当前配置
    client_ip = User_Selected[user_ip]["client"]
    server_ip = User_Selected[user_ip]["server"]
    server_port = User_Selected[user_ip]["port"]

    # 渲染模板并返回
    resp = make_response(render_template(
        "index.html",
        project_name=pro_name,
        filter_client=client_ip,
        filter_server=json.dumps(server_ip),
        filter_port=json.dumps(server_port)
    ))
    return resp


# ====================== 协议捕获控制接口 ======================
@app.route('/start')
def start():
    """启动协议捕获（不保存文件）"""
    user_ip = request.remote_addr
    # 校验配置
    if User_Selected[user_ip]["client"] == "":
        response = make_response(json.dumps(['no filter']))
    elif User_Selected[user_ip]["project"] == "":
        response = make_response(json.dumps(['no project']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            # 设置捕获配置
            Agent_Sockets[user_selected_client_ip]["project"] = User_Selected[user_ip]["project"]
            Agent_Sockets[user_selected_client_ip]["processing_server"] = User_Selected[user_ip]["server"]
            Agent_Sockets[user_selected_client_ip]["processing_port"] = User_Selected[user_ip]["port"]
            Agent_Sockets[user_selected_client_ip]["capture"] = True
            Agent_Sockets[user_selected_client_ip]["capture_starttime"] = time.time()
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['error']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/startstore')
def startstore():
    """启动协议捕获并保存为JSON文件（不含二进制流）"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "":
        response = make_response(json.dumps(['no filter']))
    elif User_Selected[user_ip]["project"] == "":
        response = make_response(json.dumps(['no project']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["project"] = User_Selected[user_ip]["project"]
            Agent_Sockets[user_selected_client_ip]["processing_server"] = User_Selected[user_ip]["server"]
            Agent_Sockets[user_selected_client_ip]["processing_port"] = User_Selected[user_ip]["port"]
            Agent_Sockets[user_selected_client_ip]["save_packets"] = True  # 开启文件保存
            Agent_Sockets[user_selected_client_ip]["capture"] = True
            Agent_Sockets[user_selected_client_ip]["capture_starttime"] = time.time()
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['error']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/startstore_bytes')
def startstore_bytes():
    """启动协议捕获并保存为JSON文件（包含Protobuf二进制流）"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "":
        response = make_response(json.dumps(['no filter']))
    elif User_Selected[user_ip]["project"] == "":
        response = make_response(json.dumps(['no project']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["project"] = User_Selected[user_ip]["project"]
            Agent_Sockets[user_selected_client_ip]["processing_server"] = User_Selected[user_ip]["server"]
            Agent_Sockets[user_selected_client_ip]["processing_port"] = User_Selected[user_ip]["port"]
            Agent_Sockets[user_selected_client_ip]["save_packets"] = True
            Agent_Sockets[user_selected_client_ip]["capture"] = True
            Agent_Sockets[user_selected_client_ip]["save_proto_bytes"] = True  # 保存二进制流
            Agent_Sockets[user_selected_client_ip]["capture_starttime"] = time.time()
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['error']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/download')
def download():
    """下载捕获的协议文件"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "":
        return jsonify({'error': '未设置客户端过滤地址!'}), 404
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            if Agent_Sockets[user_selected_client_ip]["capture_filepath"] == "":
                return jsonify({'error': '不存在录包文件!'}), 404
            else:
                # 发送文件（作为附件下载）
                return send_file(Agent_Sockets[user_selected_client_ip]["capture_filepath"], as_attachment=True)
        else:
            return jsonify({'error': '不存在录包文件!'}), 404


@app.route('/stop')
def stop():
    """停止协议捕获"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "":
        response = make_response(json.dumps(['no filter']))
    elif User_Selected[user_ip]["project"] == "":
        response = make_response(json.dumps(['no project']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            # 停止捕获并关闭文件
            Agent_Sockets[user_selected_client_ip]["capture"] = False
            Agent_Sockets[user_selected_client_ip]["save_packets"] = False
            Agent_Sockets[user_selected_client_ip]["save_proto_bytes"] = False
            Agent_Sockets[user_selected_client_ip]["translater"].stop_write_file()
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['ok']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/clear')
def clear():
    """清空捕获的协议列表"""
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        Agent_Sockets[user_selected_client_ip]["translater"].cleardata()
    response = make_response(json.dumps(['ok']))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 协议列表接口 ======================
@app.route('/netpackets')
def netpackets():
    """获取当前捕获的协议列表（非隐藏）"""
    jsonobj = []
    user_ip = request.remote_addr
    if user_ip in User_Selected:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            # 仅返回未隐藏的协议
            for key in Agent_Sockets[user_selected_client_ip]["datalist"].keys():
                if Agent_Sockets[user_selected_client_ip]["datalist"][key]['is_hide'] == False:
                    jsonobj.append(Agent_Sockets[user_selected_client_ip]["datalist"][key]['json'])
    response = make_response(json.dumps(jsonobj))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/netpackets_automodify')
def netpackets_automodify():
    """获取自动篡改的协议列表"""
    jsonobj = []
    user_ip = request.remote_addr
    if user_ip in User_Selected:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            for key in Agent_Sockets[user_selected_client_ip]["automodify_list"].keys():
                jsonobj.append(Agent_Sockets[user_selected_client_ip]["automodify_list"][key]['json'])
    response = make_response(json.dumps(jsonobj))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/netpackets_block')
def netpackets_block():
    """获取隐藏的协议列表"""
    jsonobj = []
    user_ip = request.remote_addr
    if user_ip in User_Selected:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            for key in Agent_Sockets[user_selected_client_ip]["hidelist"].keys():
                jsonobj.append(Agent_Sockets[user_selected_client_ip]["hidelist"][key]['json'])
    response = make_response(json.dumps(jsonobj))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/netpackets_sended')
def netpackets_sended():
    """获取已发送的协议列表"""
    jsonobj = []
    user_ip = request.remote_addr
    if user_ip in User_Selected:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            for key in Agent_Sockets[user_selected_client_ip]["sendedlist"].keys():
                jsonobj.append(Agent_Sockets[user_selected_client_ip]["sendedlist"][key]['json'])
    response = make_response(json.dumps(jsonobj))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/netpackets_sendplan')
def netpackets_sendplan():
    """获取预发送计划的协议列表"""
    jsonobj = []
    user_ip = request.remote_addr
    if user_ip in User_Selected:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            for key in Agent_Sockets[user_selected_client_ip]["sendplanlist"].keys():
                jsonobj.append(Agent_Sockets[user_selected_client_ip]["sendplanlist"][key]['json'])
    response = make_response(json.dumps(jsonobj))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 自动篡改控制接口 ======================
@app.route('/automodify_clear')
def automodify_clear():
    """清空自动篡改规则"""
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        Agent_Sockets[user_selected_client_ip]["translater"].clear_automodify_data()
    response = make_response(json.dumps(['ok']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/auto_modify', methods=['POST'])
def auto_modify():
    """添加自动篡改规则
    参数：
        index - 协议索引
        type - 类型（1=捕获的协议）
        request.data - 篡改后的JSON数据
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    json_data = request.data
    if sel_index != 0 and sel_type == 1:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].automodify(json_data, sel_index, sel_type)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/auto_update_modify', methods=['POST'])
def auto_update_modify():
    """更新自动篡改规则
    参数：
        index - 自动篡改列表索引
        type - 类型（2=自动篡改的协议）
        request.data - 新的篡改规则
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    json_data = request.data
    if sel_index != 0 and sel_type == 2:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].update_automodify_data(json_data, sel_index, sel_type)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 协议发送控制接口 ======================
@app.route('/sended_clear')
def sended_clear():
    """清空已发送的协议列表"""
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        Agent_Sockets[user_selected_client_ip]["translater"].clear_sended_data()
    response = make_response(json.dumps(['ok']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/packet_send', methods=['POST'])
def packet_send():
    """发送单个协议包
    参数：
        index - 协议索引
        type - 类型（1=捕获的协议）
        request.data - 发送的JSON数据
    """
    user_ip = request.remote_addr
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    json_data = request.data
    if sel_index != 0 and sel_type == 1:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].senddata(json_data, sel_index, sel_type)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/packet_send_n', methods=['POST'])
def packet_send_n():
    """多次发送协议包
    参数：
        index - 协议索引
        type - 类型（1=捕获的协议）
        time - 总发送时间（秒）
        count - 发送次数
        request.data - 发送的JSON数据
    """
    user_ip = request.remote_addr
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    send_time = int(request.args.get('time'))
    send_count = int(request.args.get('count'))
    json_data = request.data
    if sel_index != 0 and sel_type == 1 and send_time >= 0 and send_count > 0:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].senddata_n(json_data, sel_index, sel_type, send_time,
                                                                            send_count)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 模糊测试接口 ======================
@app.route('/fuzz_attack')
def fuzz_attack():
    """启动模糊测试（持续发送篡改后的协议包）
    参数：
        index - 协议索引
        type - 类型（1=捕获的协议）
    """
    user_ip = request.remote_addr
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    if sel_index != 0 and sel_type == 1:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].autosendfuzz(sel_index, sel_type)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/fuzz_attack_stop')
def fuzz_attack_stop():
    """停止模糊测试"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "" or len(User_Selected[user_ip]["server"]) == 0:
        response = make_response(json.dumps(['no filter']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].stopsendfuzz()
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['error']))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 预发送计划接口 ======================
@app.route('/packet_sendplan_add', methods=['POST'])
def packet_sendplan_add():
    """添加预发送计划
    参数：
        index - 协议索引
        type - 类型（1=捕获的协议）
        time - 延迟时间（毫秒）
        request.data - 发送的JSON数据
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    wait_millisecond = max(0.0, float(request.args.get('time')))  # 确保非负
    json_data = request.data
    if sel_index != 0 and sel_type == 1:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].sendplan_add(json_data, sel_index, sel_type,
                                                                              wait_millisecond)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/sendplan_clear')
def sendplan_clear():
    """清空预发送计划"""
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        Agent_Sockets[user_selected_client_ip]["translater"].clear_sendplan_data()
    response = make_response(json.dumps(['ok']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/delete_sendplan')
def delete_sendplan():
    """删除指定预发送计划
    参数：
        index - 预发送计划索引
        type - 类型（5=预发送的协议）
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    if sel_index != 0 and sel_type == 5:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].delete_sendplan(sel_index)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/update_sendplan', methods=['POST'])
def update_sendplan():
    """更新预发送计划
    参数：
        index - 预发送计划索引
        type - 类型（5=预发送的协议）
        request.data - 新的协议数据
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    json_data = request.data
    if sel_index != 0 and sel_type == 5:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].update_sendplan_data(json_data, sel_index, sel_type)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/sendplan_sendall')
def sendplan_sendall():
    """执行所有预发送计划"""
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        Agent_Sockets[user_selected_client_ip]["translater"].sendplan_sendall()
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 协议详情接口 ======================
@app.route('/details')
def details():
    """获取指定协议的详情
    参数：
        index - 协议索引
        type - 类型（1=捕获的/2=自动篡改的/3=隐藏的/4=已发送的/5=预发送的）
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        json_string = Agent_Sockets[user_selected_client_ip]["translater"].getpacketdetailstring(sel_index, sel_type)
    else:
        json_string = ""
    response = make_response(json_string)
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 协议隐藏控制接口 ======================
@app.route('/hidepacket')
def hidepacket():
    """隐藏指定协议
    参数：
        index - 协议索引
        type - 类型（1=捕获的协议）
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    if sel_index != 0 and sel_type == 1:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].hidedata(sel_index)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/unhidepacket')
def unhidepacket():
    """取消隐藏指定协议
    参数：
        index - 隐藏协议索引
        type - 类型（3=隐藏的协议）
    """
    sel_index = int(request.args.get('index'))
    sel_type = int(request.args.get('type'))
    if sel_index != 0 and sel_type == 3:
        user_ip = request.remote_addr
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["translater"].unhidedata(sel_index)
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/hidepacket_clear')
def hidepacket_clear():
    """清空隐藏协议列表（恢复所有协议显示）"""
    user_ip = request.remote_addr
    user_selected_client_ip = User_Selected[user_ip]["client"]
    if user_selected_client_ip in Agent_Sockets:
        Agent_Sockets[user_selected_client_ip]["translater"].clearhidedata()
    response = make_response(json.dumps([]))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 上行包拦截接口 ======================
@app.route('/block_up')
def block_up():
    """开启上行包拦截"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "" or len(User_Selected[user_ip]["server"]) == 0:
        response = make_response(json.dumps(['no filter']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["processing_server"] = User_Selected[user_ip]["server"]
            Agent_Sockets[user_selected_client_ip]["processing_port"] = User_Selected[user_ip]["port"]
            Agent_Sockets[user_selected_client_ip]["block_up"] = True
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['error']))
    response.headers["Content-type"] = "application/json"
    return response


@app.route('/close_block')
def close_block():
    """关闭上行包拦截（发送所有拦截的包）"""
    user_ip = request.remote_addr
    if User_Selected[user_ip]["client"] == "" or len(User_Selected[user_ip]["server"]) == 0:
        response = make_response(json.dumps(['no filter']))
    else:
        user_selected_client_ip = User_Selected[user_ip]["client"]
        if user_selected_client_ip in Agent_Sockets:
            Agent_Sockets[user_selected_client_ip]["block_up"] = False
            response = make_response(json.dumps(['ok']))
        else:
            response = make_response(json.dumps(['error']))
    response.headers["Content-type"] = "application/json"
    return response


# ====================== 服务重启接口 ======================
@app.route('/restart_app', methods=['POST'])
def restart_app():
    """重启应用（更新协议仓库）
    参数：proto_branch - 协议仓库分支名
    """
    user_ip = request.remote_addr
    if User_Selected[user_ip]["project"] == "":
        return make_response(json.dumps(['no project']))
    project_name = User_Selected[user_ip]["project"] + "_netpackets"
    if request.form['proto_branch'] == "":
        return make_response(json.dumps(['no git branch']))
    proto_branch = request.form['proto_branch']

    # 执行重启脚本（异步）
    try:
        shell_path = os.path.join(os.getcwd(), 'restart.sh')
        subprocess.Popen(f"sh {shell_path} {project_name} {proto_branch}", shell=True)
    except Exception as e:
        return make_response(json.dumps([str(e)]))
    response = make_response(json.dumps(['ok']))
    return response


# ====================== 应用入口 ======================
if __name__ == '__main__':
    # 获取Web端口（优先环境变量，默认7001）
    # web_port = os.getenv('WebPort')
    web_port = 7001
    if web_port is None:
        print('Please set WebPort env variable! Quit..')
    else:
        # 获取本地IP
        local_ip = str(socket.gethostbyname(socket.gethostname()))
        print('Web url: http://%s:%s' % (local_ip, web_port))

        # 启动Gevent WSGI服务器
        web_server = pywsgi.WSGIServer((local_ip, int(web_port)), app)


        # 信号处理函数（优雅关闭服务）
        def signal_handler(sig, frame):
            if agent.agent_server is not None:
                print("Received SIGINT. Shutting down agent...")
                agent.agent_server.shutdown()
                agent.thread2.join()
            print("Stop web server...")
            web_server.stop()
            os._exit(0)


        # 注册SIGINT信号处理（Ctrl+C）
        signal.signal(signal.SIGINT, signal_handler)
        # 启动服务器（持续运行）
        web_server.serve_forever()