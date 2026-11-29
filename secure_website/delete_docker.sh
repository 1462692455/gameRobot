#!/bin/sh
# 脚本解释器声明：使用/bin/sh执行（兼容POSIX标准）

# 设置系统字符编码为UTF-8，避免中文乱码
export LANG=zh_CN.UTF-8

# 定义shell执行日志文件路径：记录脚本运行过程和结果
LOG_FILE="/var/log/protocol_delete.log"

# 日志记录函数：格式化时间并写入日志文件
# 参数：$1 - 要记录的日志内容
log_message() {
    echo "$(date "+%Y-%m-%d %H:%M:%S") $1" >> "$LOG_FILE"
}

# 记录脚本开始执行（分隔符区分每次执行）
log_message "=====================【删除协议测试服务容器】===================="

# 参数验证：检查是否传入容器名称参数
if [ -z "$1" ]; then
    log_message "错误：未提供容器名称参数"
    exit 1  # 参数为空，退出脚本（退出码1表示错误）
fi

# 获取传入的容器名称参数并赋值给变量
CONTAINER_NAME="$1"
log_message "容器名称: $CONTAINER_NAME"

# 检查容器是否存在：
# 1. docker ps -a --format "{{.Names}}"：列出所有容器（包括已停止）的名称
# 2. grep -wq "${CONTAINER_NAME}"：精确匹配容器名称，静默模式（不输出）
if docker ps -a --format "{{.Names}}" | grep -wq "${CONTAINER_NAME}"; then
    log_message "正在停止并删除容器 $CONTAINER_NAME..."
    # 停止容器并删除容器：两个命令需同时成功（&&）
    if docker stop "$CONTAINER_NAME" && docker rm "$CONTAINER_NAME"; then
        log_message "容器 $CONTAINER_NAME 删除成功！"
    else
        log_message "删除容器 $CONTAINER_NAME 失败！"
        exit 1  # 删除失败，退出脚本（退出码1）
    fi
else
    # 容器不存在，无需操作
    log_message "容器 $CONTAINER_NAME 不存在，无需删除。"
fi

# 清理未使用的Docker镜像：
# 1. docker image prune：清理悬空镜像
# 2. -a：清理所有未使用的镜像（包括未被任何容器引用的）
# 3. -f：强制清理（无需交互确认）
# 4. > /dev/null：屏蔽命令输出（仅记录结果）
log_message "正在清理未使用的镜像..."
if docker image prune -a -f > /dev/null; then
    log_message "镜像清理完成"
else
    log_message "镜像清理过程中出现错误"
fi

# 记录脚本执行完毕
log_message "脚本执行完毕"
exit 0  # 脚本正常退出（退出码0表示成功）