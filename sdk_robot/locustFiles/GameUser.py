# -*- coding: utf-8 -*-
"""
GameUser.py - Locust性能测试用户类定义脚本
功能概述：
1. 定义了基于FastHttpUser的游戏用户测试类
2. 提供自定义Web UI路由，支持动态修改请求配置（URL、Headers、Body）
3. 实现Master-Worker模式下的Worker节点ID和数量分配
4. 定义了基础的游戏用户测试基类，支持多IP接口关联
"""
# 导入Locust核心模块，FastHttpUser用于高性能HTTP请求，events用于事件监听
from locust import FastHttpUser, events
# 导入Locust运行器相关类，用于区分本地/主节点/工作节点运行模式
from locust.runners import LocalRunner, MasterRunner, WorkerRunner
# 导入FastHttpSession用于自定义HTTP会话
from locust.contrib.fasthttp import FastHttpSession
# 导入Flask相关模块，用于扩展Locust的Web UI
from flask import Flask, request, jsonify
from locust.web import WebUI
# 导入json模块，用于处理JSON数据的序列化/反序列化
import json

# ===================== 全局配置变量 =====================
# 自定义请求配置字典，存储默认的接口请求参数
custom_config = {
    # 默认请求URL
    "url": "/external/askExternalLoginCodeForServerReq",
    # 默认请求头信息
    "headers": {"appId": "1023", "appSecret": "ac546971r094k90"},
    # 默认请求体数据
    "body": {
        "appId": "1023",  # 应用ID
        "accountId": "269400",  # 账号ID
        "accountType": 1  # 账号类型
    }
}


# ===================== Web UI扩展函数 =====================
def add_custom_routes():
    """
    自定义Web UI路由处理函数
    功能：
    1. GET请求：返回自定义配置表单页面，展示当前的URL、Headers、Body配置
    2. POST请求：接收表单提交的配置，更新全局custom_config变量
    返回：
    - POST请求：JSON格式的操作结果（成功/失败）
    - GET请求：HTML表单页面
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

            # 更新全局配置
            custom_config["url"] = url_str
            custom_config["headers"] = headers
            custom_config["body"] = body

            # 返回成功响应
            return jsonify({"status": "success", "message": "updated!"})
        except Exception as e:
            # 捕获异常并返回错误信息
            return jsonify({"status": "error", "message": f"error: {str(e)}"})

    # GET请求时返回配置表单页面
    return f"""
    <html>
        <body>
            <h2>自定义请求配置</h2>
            <form method="post">
                <h3>URL</h3>
                <textarea name="url" rows="2" cols="80">
{custom_config['url']}
                </textarea><br>
                <h3>Headers</h3>
                <textarea name="headers" rows="5" cols="80">
{json.dumps(custom_config['headers'], ensure_ascii=False, sort_keys=False, indent=2)}
                </textarea><br>
                <h3>JSON Body</h3>
                <textarea name="body" rows="35" cols="80">
{json.dumps(custom_config['body'], ensure_ascii=False, sort_keys=False, indent=2)}
                </textarea><br>
                <input type="submit" value="更新配置" style="width: 150px; height: 50px; font-size: 18px;">
            </form>
        </body>
    </html>
    """


# ===================== 事件监听函数 =====================
@events.init.add_listener
def on_locust_init(environment, **_kwargs):
    """
    Locust初始化事件监听器
    触发时机：Locust启动初始化时
    功能：
    1. 非Master节点：注册自定义消息类型"worker_count_and_id"，用于传递Worker节点信息
    2. 非Worker节点：添加自定义Web UI路由（/custom），避免重复添加
    """
    # 判断当前运行器不是MasterRunner（主节点）
    if not isinstance(environment.runner, MasterRunner):
        # 检查是否已注册"worker_count_and_id"消息类型
        if "worker_count_and_id" not in environment.runner.custom_messages:
            # 注册自定义消息类型，关联处理函数setup_worker_count_and_id
            environment.runner.register_message("worker_count_and_id", setup_worker_count_and_id)

    # 判断当前运行器不是WorkerRunner（工作节点）且未添加自定义路由
    if not isinstance(environment.runner, WorkerRunner) and not hasattr(environment, "is_custom_route_added"):
        # 添加自定义路由 /custom，支持GET/POST方法，关联处理函数add_custom_routes
        environment.web_ui.app.add_url_rule("/custom", view_func=add_custom_routes, methods=["GET", "POST"])
        # 标记已添加自定义路由，防止重复添加
        environment.is_custom_route_added = True


def setup_worker_count_and_id(environment, msg, **kwargs):
    """
    处理Worker节点ID和数量的消息回调函数
    功能：接收Master节点发送的Worker总数和当前Worker的ID，存储到environment中
    参数：
    - environment: Locust运行环境对象
    - msg: 包含数据的消息对象，data[0]为Worker总数，data[1]为当前Worker ID
    """
    # 存储Worker节点总数
    environment.worker_total_count = msg.data[0]
    # 存储当前Worker节点ID
    environment.my_worker_id = msg.data[1]


@events.test_start.add_listener
def on_test_start(environment, **_kwargs):
    """
    测试开始事件监听器
    触发时机：性能测试开始时
    功能：
    1. 初始化phone_index计数器（用于手机号分配）
    2. 为每个Worker节点分配唯一的ID和总数信息
    """
    # 初始化手机号索引计数器
    environment.phone_index = 0

    # 判断当前不是Worker节点（即Master节点或本地运行）
    if not isinstance(environment.runner, WorkerRunner):
        # 本地运行模式（无Master-Worker）
        if isinstance(environment.runner, LocalRunner):
            worker = environment.runner
            # 发送消息：Worker总数1，ID为0
            environment.runner.send_message("worker_count_and_id", (1, 0), worker.client_id)
        else:
            # Master-Worker模式，获取所有Worker客户端
            workers = environment.runner.clients.values()
            # 获取Worker节点总数
            worker_count = environment.runner.worker_count
            # 为每个Worker节点分配ID（从0开始）
            for i, worker in enumerate(workers):
                environment.runner.send_message("worker_count_and_id", (worker_count, i), worker.id)


# ===================== 测试用户类定义 =====================
class GameUser(FastHttpUser):
    """
    基础游戏用户测试类（抽象类）
    说明：
    - abstract = True 表示该类为抽象类，不能直接实例化，仅作为父类继承
    - 基于FastHttpUser实现高性能HTTP请求
    """
    # 标记为抽象类
    abstract = True
    # 测试目标服务器地址
    host = "http://172.16.0.223:8080"

    def __init__(self, environment):
        """
        构造函数
        参数：
        - environment: Locust运行环境对象
        """
        # 调用父类构造函数
        super().__init__(environment)


"""
用于关联接口时输入多个ip
"""


class GameUserServer(FastHttpUser):
    """
    支持多IP接口关联的游戏用户测试类（抽象类）
    扩展功能：自定义FastHttpSession，支持指定不同的服务器地址
    """
    # 标记为抽象类
    abstract = True
    # 默认测试目标服务器地址
    host = "http://172.16.0.223:8080"

    def __init__(self, environment):
        """
        构造函数
        参数：
        - environment: Locust运行环境对象
        功能：初始化自定义的FastHttpSession，支持多服务器地址关联
        """
        # 调用父类构造函数
        super().__init__(environment)
        # 初始化自定义的FastHttpSession对象，用于多IP接口请求
        self.server_host = FastHttpSession(
            environment=environment,  # Locust运行环境
            base_url=self.server_host,  # 服务器基础地址
            network_timeout=self.network_timeout,  # 网络超时时间
            connection_timeout=self.connection_timeout,  # 连接超时时间
            max_redirects=self.max_redirects,  # 最大重定向次数
            max_retries=self.max_retries,  # 最大重试次数
            insecure=self.insecure,  # 是否忽略SSL证书验证
            concurrency=self.concurrency,  # 并发数
            user=self  # 关联的用户对象
        )

    @classmethod
    def json(cls):
        """
        类方法：返回默认的服务器配置
        返回：包含server_host的字典
        """
        return {
            "server_host": "http://172.16.0.223:8080"
        }