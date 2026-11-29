# -*- coding: utf-8 -*-
"""
SdkGameUser.py - 针对SDK游戏接口的Locust性能测试用户类定义脚本
功能概述：
1. 扩展Locust Web UI，支持动态修改请求配置（URL、Headers、Body）
2. 实现Master-Worker模式下Worker节点ID分配和手机号生成
3. 为每个Worker节点维护独立的存储字典，用于保存token、deviceId、手机号等关键参数
4. 定义SDK游戏用户测试类，支持API请求加密/解密、多服务器地址请求
"""
# 导入Locust核心模块，FastHttpUser用于高性能HTTP请求，events用于事件监听
from locust import FastHttpUser, events
# 导入Locust运行器相关类，用于区分本地/主节点/工作节点运行模式
from locust.runners import LocalRunner, MasterRunner, WorkerRunner
# 导入FastHttpSession用于自定义HTTP会话
from locust.contrib.fasthttp import FastHttpSession
# 导入Flask相关模块，用于扩展Locust的Web UI
from flask import request, jsonify
from locust.web import WebUI
# 导入json模块，用于处理JSON数据的序列化/反序列化
import json

# 导入自定义工具模块，包含API加密/解密、签名生成等工具函数
from tools import api_utils
# 导入自定义响应处理模块，用于统一处理API响应
from tools import handle_resp

# ===================== 全局配置变量 =====================
# 自定义请求配置字典，存储默认的SDK接口请求参数
custom_config = {
    # 默认请求URL（SDK登录码获取接口）
    "url": "/external/askExternalLoginCodeForServerReq",
    # 默认请求头信息（包含应用ID和密钥）
    "headers": {"appId": "1023", "appSecret": "ac546971r094k90"},
    # 默认请求体数据（包含应用ID、账号ID、账号类型）
    "body": {
        "appId": "1023",  # 应用ID
        "accountId": "269400",  # 账号ID
        "accountType": 1  # 账号类型
    }
}


# ===================== Web UI扩展函数 =====================
def add_custom_routes():
    """
    自定义Web UI路由处理函数（路径：/custom）
    功能：
    1. GET请求：返回自定义配置表单页面，展示当前的URL、Headers、Body配置
    2. POST请求：接收表单提交的配置，更新全局custom_config变量
    返回：
    - POST请求：JSON格式的操作结果（success/error）
    - GET请求：HTML配置表单页面
    """
    # 判断请求方法是否为POST（提交配置）
    if request.method == "POST":
        try:
            # 从表单中获取URL参数并去除首尾空格
            url_str = request.form.get("url", "").strip()
            # 从表单中获取Headers参数（JSON字符串）
            headers_str = request.form.get("headers", "")
            # 将JSON字符串解析为字典
            headers = json.loads(headers_str)
            # 从表单中获取Body参数，默认值为空字典
            body_str = request.form.get("body", "{}")
            # 将JSON字符串解析为字典
            body = json.loads(body_str)

            # 更新全局请求配置
            custom_config["url"] = url_str
            custom_config["headers"] = headers
            custom_config["body"] = body

            # 返回成功响应
            return jsonify({"status": "success", "message": "updated!"})
        except Exception as e:
            # 捕获异常并返回错误信息
            return jsonify({"status": "error", "message": f"error: {str(e)}"})

    # GET请求时返回配置表单页面（包含当前配置的展示）