"""
handle_resp.py - 接口响应统一处理工具库
功能概述：
1. 标准化响应结果判定逻辑，统一失败/成功标记规则
2. 基于errorCode字段判断接口业务层面的成败
3. 提供Mock接口的简单判定（仅校验HTTP状态码）
4. 处理JSON解析异常，保证程序鲁棒性
"""


def handle_resp(resp):
    """
    处理Locust请求响应（针对带有js属性的响应对象）
    判定规则：
    1. 响应JSON中必须包含errorCode字段
    2. errorCode为0表示业务成功，否则标记为失败
    3. 缺失errorCode字段也标记为失败
    参数：
        resp: Locust的FastHttpResponse响应对象，包含js（解析后的JSON）、text（原始文本）等属性
    返回：
        dict: 解析后的响应JSON数据（resp.js），若无则返回None
    副作用：
        - 调用resp.failure()标记请求失败（Locust统计）
        - 调用resp.success()标记请求成功（Locust统计）
    """
    # 如果响应JSON解析结果为None，不做处理直接返回
    if resp.js is None:
        pass
    # 检查响应JSON中是否缺少errorCode字段（业务必选字段）
    elif "errorCode" not in resp.js:
        # 标记请求失败，并记录错误信息（包含原始响应内容）
        resp.failure(f"响应中缺少 'errorCode' 字段，响应内容：{resp.text}")
    # 检查errorCode是否为0（业务成功标识）
    elif resp.js["errorCode"] != 0:
        # 构造错误信息，包含异常的errorCode值和原始响应
        error_msg = f"errorCode 返回值异常：{resp.js['errorCode']}, 响应内容: {resp.text}"
        # 标记请求失败
        resp.failure(error_msg)
    else:
        # errorCode为0，标记请求成功
        resp.success()
    # 返回解析后的JSON数据，供后续业务逻辑使用
    return resp.js


def handle_res_json(res):
    """
    处理通用HTTP响应（手动解析JSON）
    判定规则与handle_resp一致，但增加了JSON解析异常处理
    参数：
        res: HTTP响应对象（需支持.json()方法和text/status_code属性）
    返回：
        dict: 解析后的JSON数据（成功时）或空字典（失败/解析异常时）
    副作用：
        - 调用res.failure()/success()标记请求成败（Locust统计）
    """
    try:
        # 一次性解析响应为JSON，避免多次解析消耗性能
        json_data = res.json()

        # 如果JSON解析结果为None，返回空字典
        if json_data is None:
            return {}

        # 检查是否缺少errorCode字段
        if "errorCode" not in json_data:
            res.failure(f"'errorCode' missing from response: {res.text}")
            return {}
        # 检查errorCode是否为0
        elif json_data["errorCode"] != 0:
            error_msg = f"'errorCode' had an unexpected value: {json_data['errorCode']}, message: {res.text}"
            res.failure(error_msg)
            return {}
        else:
            # 业务成功，标记请求成功并返回JSON数据
            res.success()
            return json_data
    except Exception as e:
        # 捕获所有异常（如JSON解析失败、属性不存在等）
        res.failure(f"JSON parsing error: {str(e)}")
        # 异常时返回空字典，避免后续代码报空指针
        return {}


"""
mock 只要是 code 200 即可
"""


def handle_mock_resp(resp):
    """
    处理Mock接口响应（极简判定规则）
    判定规则：仅校验HTTP状态码是否为200，不关注业务字段
    参数：
        resp: Locust响应对象，需包含js、status_code、text属性
    返回：
        None
    副作用：
        - 状态码非200时调用resp.failure()标记失败
    """
    # 检查响应JSON存在且HTTP状态码为200
    if resp.js and resp.status_code == 200:
        pass  # 符合预期，不做处理（默认视为成功）
    else:
        # 状态码非200，标记失败并记录错误信息
        resp.failure(f"resp not 200 ！！！ {resp.status_code}, res:{resp.text}")