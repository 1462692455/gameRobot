#!/bin/sh
# 脚本功能：查找并强制终止占用8089端口的Locust进程

# 打印提示信息：告知用户正在执行进程查找和终止操作
echo "正在查找并终止所有 Locust 进程..."

# 核心命令：查找并终止Locust进程（分步解析）
# 1. ps -aux：列出系统中所有运行的进程（a:所有用户, u:显示用户信息, x:显示无终端的进程）
# 2. grep locust：筛选出包含"locust"关键字的进程（Locust相关进程）
# 3. grep 8089：进一步筛选出占用8089端口的Locust进程（Locust默认Web端口）
# 4. awk '{print $2}'：提取进程列表中的第二列（进程ID，PID）
# 5. xargs kill -9：将提取的PID作为参数，执行强制终止命令（kill -9 为强制杀死，无法忽略）
ps -aux | grep locust | grep 8089 | awk '{print $2}' | xargs kill -9

# 检查上一条命令的执行结果（$? 为上一条命令的退出码）
# $? -eq 0：表示上一条命令执行成功（退出码为0）
if [ $? -eq 0 ]; then
    # 执行成功：提示Locust进程已终止
    echo "所有 Locust 进程已成功终止。"
else
    # 执行失败：提示未找到进程或终止失败（如无匹配进程、权限不足等）
    echo "未找到 Locust 进程，或终止失败。"
fi