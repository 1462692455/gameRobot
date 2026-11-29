#!/bin/sh
# 脚本解释器声明：使用/bin/sh执行

# 设置系统字符编码为UTF-8，避免中文乱码
export LANG=zh_CN.UTF-8

# 定义shell执行日志文件路径
LOG_FILE="/var/log/sdk_robot.log"

# 写入日志分隔符，标记"删除容器"操作开始
echo "=====================【删除容器】====================" >> $LOG_FILE

# 定义日志写入函数：添加时间戳后写入指定日志文件
log_message() {
    # 参数$1：要记录的日志内容
    # $(date "+%Y-%m-%d %H:%M:%S")：生成格式化的当前时间戳
    echo "$(date "+%Y-%m-%d %H:%M:%S") $1" >> "$LOG_FILE"
}

# 获取脚本所在的工作目录（解决脚本在不同路径执行的问题）
# cd "$(dirname "$0")"：进入脚本所在目录
# pwd：获取当前目录的绝对路径
WORKDIR=$(cd "$(dirname "$0")";pwd)

# 获取脚本第一个入参作为基础容器名称
# $1：脚本执行时传入的第一个参数（如：sdk_test）
CONTAINER_NAME="$1"
# 记录传入的容器名称参数
log_message "容器名称参数： $CONTAINER_NAME"

# 拼接完整的容器名称（固定后缀_standalone）
# 例如：传入sdk_test → sdk_test_standalone
CONTAINER_COMPLETE="${CONTAINER_NAME}_standalone"
# 记录拼接后的完整容器名称
log_message "完整的容器名称： $CONTAINER_COMPLETE"

# 删除已有的目标容器（先检查存在性，再停止+删除）
# docker ps -a --format "{{.Names}}"：列出所有容器（包括已停止）的名称
# grep -wq "${CONTAINER_COMPLETE}"：精确匹配容器名称，静默模式（无输出）
if docker ps -a --format "{{.Names}}" | grep -wq "${CONTAINER_COMPLETE}"; then
    # 停止目标容器
    docker stop "${CONTAINER_COMPLETE}"
    log_message "开始停止 ${CONTAINER_COMPLETE}容器..."
    # 删除已停止的目标容器
    docker rm "${CONTAINER_COMPLETE}"
    log_message "已删除 ${CONTAINER_COMPLETE}容器！"
fi

# 删除未被使用的Docker镜像（包括悬空镜像）
# docker image prune -af：
#   -a：删除所有未被使用的镜像（不仅是悬空镜像）
#   -f：强制删除，无需确认
output=$(docker image prune -af)

# 判断镜像清理结果
# [[ "$output" == *"Deleted"* ]]：检查输出中是否包含"Deleted"关键字
if [[ "$output" == *"Deleted"* ]]; then
  # 有镜像被删除时记录日志
  log_message "删除了未被使用的镜像"
else
  # 无镜像被删除时记录日志
  log_message "当前镜像都被引用，没有被删除的镜像"
fi

# 脚本正常退出（0表示执行成功）
exit 0