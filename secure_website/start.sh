#!/bin/sh
# 脚本解释器声明：使用/bin/sh执行（兼容POSIX标准）

# 开启调试模式：执行脚本时输出所有执行的命令及参数（便于排查启动问题）
set -x

# 定义Gunicorn命令变量（便于后续维护/替换）
GUNICORN_CMD="gunicorn"

# 从环境变量读取Web服务端口（协议测试网站的访问端口）
WEB_PORT="$WEB_PORT"
# 从环境变量读取Agent端口（Socks5代理服务端口）
AGENT_PORT="$AGENT_PORT"

# 将Agent端口写入系统环境变量（供Python程序agent.py读取）
export WebAgentPort=$AGENT_PORT

# 使用gunicorn启动Flask Web应用（核心启动命令）
# 关键参数说明：
# -b 0.0.0.0:$WEB_PORT：绑定所有网卡的$WEB_PORT端口（允许外部访问）
# -k gevent：使用gevent异步工作模式（适配Socks5代理的高并发场景）
# -w 1：启动1个工作进程（避免多进程导致Agent端口冲突）
# --access-logfile -：访问日志输出到标准输出（容器日志可捕获）
# --error-logfile error.log：错误日志写入当前目录的error.log文件
# web:app：指定Flask应用入口（web.py中的app实例）
$GUNICORN_CMD -b 0.0.0.0:$WEB_PORT -k gevent -w 1 --access-logfile - --error-logfile error.log web:app

# 启动成功提示：输出当前启动的端口信息（便于日志排查）
echo "=> Starting protocol, Web port:$WEB_PORT，Agent port:$WebAgentPort"