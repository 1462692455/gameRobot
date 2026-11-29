#!/bin/sh
# 脚本功能：快速查找并强制终止所有Locust压测进程，适用于压测结束后清理残留进程

# 打印操作提示（便于终端查看执行状态）
echo "正在查找并终止所有 Locust 进程..."

# 核心操作：查找并强制终止Locust进程
# 1. pgrep -f locust：按进程名过滤，查找所有包含"locust"关键字的进程ID（PID）
#    -f 参数：匹配整个命令行，避免漏杀带参数的locust进程（如locust -f test.py）
# 2. xargs kill -9：将pgrep找到的PID传递给kill命令，强制终止（-9为SIGKILL信号，无法被进程忽略）
pgrep -f locust | xargs kill -9

# 检查进程终止操作的返回码，输出结果提示
# $?：获取上一条命令（kill -9）的执行返回码，0=成功，非0=失败
if [ $? -eq 0 ]; then
    echo "所有 Locust 进程已成功终止。"
else
    echo "未找到 Locust 进程，或终止失败。"
fi