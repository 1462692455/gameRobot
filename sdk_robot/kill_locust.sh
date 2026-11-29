#!/bin/bash
# 脚本功能：查找并强制终止关联8089端口的所有Locust进程
# 适用于配合start_locust.sh脚本停止Locust压测集群（master+worker）

echo "正在查找并终止所有 Locust 进程..."

# 分步解析：
# 1. ps -aux：列出系统中所有运行的进程
# 2. grep locust：筛选出包含"locust"关键字的进程
# 3. grep 8089：进一步筛选出关联8089端口的Locust进程（精准匹配目标进程）
# 4. awk '{print $2}'：提取进程的PID（第二列）
# 5. xargs kill -9：将提取的PID作为参数，强制终止对应进程
ps -aux | grep locust | grep 8089 | awk '{print $2}' | xargs kill -9

# 检查上一条命令的执行结果（$?为0表示执行成功，非0表示执行失败）
if [ $? -eq 0 ]; then
    echo "所有 Locust 进程已成功终止。"
else
    echo "未找到 Locust 进程，或终止失败。"
fi