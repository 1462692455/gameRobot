#!/bin/sh
# 脚本功能：根据不同模式（master/worker/standalone）启动Locust压测进程
# 适配场景：分布式压测（master+worker）、单机压测（standalone），支持动态参数配置

# ========== 基础变量初始化 ==========
# 定义Locust核心命令（便于后续修改/扩展）
LOCUST_CMD="locust"
# 基础启动参数：指定压测场景文件（SCENARIO_FILE为外部传入的环境变量）
LOCUST_OPTS="-f $SCENARIO_FILE"
# 读取压测模式（LOCUST_MODE为外部传入的环境变量，可选值：master/worker/standalone）
LOCUST_MODE="$LOCUST_MODE"

# 打印当前压测模式（便于终端/日志查看启动状态）
echo "=> Locust mode： $LOCUST_MODE"

# ========== 系统资源限制解除 ==========
# 解除core文件大小限制（生成core dump，便于进程崩溃时调试）
ulimit -c unlimited
# 解除内存使用限制（避免压测时因内存不足被系统杀死）
ulimit -m unlimited
# 解除栈大小限制（避免高并发压测时栈溢出）
ulimit -s unlimited
# 解除CPU时间限制（允许压测进程长期运行）
ulimit -t unlimited

# ========== 按模式拼接启动参数 ==========
# 1. 主节点模式（master）：用于分布式压测的控制节点
if [ "$LOCUST_MODE" = "master" ]; then
  # 拼接master模式参数：
  # --class-picker：启用类选择器（支持Web UI选择指定压测类）
  # --master：以主节点模式启动
  # --web-port $WEB_PORT：指定Web UI端口（外部传入）
  # --master-bind-port $MASTER_BIND_PORT：指定主节点绑定端口（用于与worker通信）
  LOCUST_OPTS="$LOCUST_OPTS --class-picker --master --web-port $WEB_PORT --master-bind-port $MASTER_BIND_PORT"

# 2. 工作节点模式（worker）：用于分布式压测的执行节点
elif [ "$LOCUST_MODE" = "worker" ]; then
  # 拼接worker模式参数：
  # --worker：以工作节点模式启动
  # --master-host $MASTER_HOST：指定主节点IP/域名（外部传入）
  # --master-port $MASTER_PORT：指定主节点通信端口（外部传入）
  LOCUST_OPTS="$LOCUST_OPTS --worker --master-host $MASTER_HOST --master-port $MASTER_PORT"

# 3. 单机模式（standalone）：独立运行压测（无主从）
elif [ "$LOCUST_MODE" = "standalone" ]; then
  # 拼接standalone模式参数：
  # --web-port $WEB_PORT：指定Web UI端口（外部传入）
  # --class-picker：启用类选择器
  LOCUST_OPTS="$LOCUST_OPTS --web-port $WEB_PORT --class-picker"
fi

# ========== 启动Locust进程 ==========
# 打印启动提示（便于确认参数是否正确）
echo "=> Starting locust"
# 打印完整启动命令（便于调试/日志追溯）
echo "$LOCUST_CMD $LOCUST_OPTS"

# 执行Locust启动命令（核心操作）
$LOCUST_CMD $LOCUST_OPTS