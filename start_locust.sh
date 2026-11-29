#!/bin/bash
# 脚本功能：一键启动Locust分布式压测集群（1个master节点 + 7个worker节点）
# 适用场景：高并发压测场景，通过多worker节点提升压测并发能力，日志独立存储便于排查

# ========== 系统资源调优 ==========
# 提升Linux系统文件描述符限制（默认限制较低，高并发压测时易出现"too many open files"错误）
# 100000：设置最大可打开文件数为10万，满足高并发网络连接需求
ulimit -n 100000

# ========== 启动Master节点 ==========
echo "启动 Locust master..."
# nohup：脱离终端后台运行，避免关闭终端导致进程退出
# locust启动参数说明：
# -f locustfiles：指定压测脚本目录/文件（locustfiles为压测场景脚本目录）
# --class-picker：启用Web UI的压测类选择功能（可手动选择要执行的压测类）
# --master：以主节点模式启动（负责分发任务、收集统计数据、提供Web UI）
# > master.log：将标准输出重定向到master.log（记录master节点日志）
# 2>&1：将标准错误重定向到标准输出（统一写入日志文件）
# &：后台运行进程
nohup locust -f locustfiles --class-picker --master > master.log 2>&1 &

# ========== 等待Master节点就绪 ==========
# 休眠4秒，确保master节点完全启动（加载配置、绑定端口），避免worker节点连接失败
sleep 4

# ========== 启动Worker节点（7个） ==========
# 循环启动7个worker节点（i从1到7）
for i in {1..7}; do
  echo "启动 Locust worker $i..."
  # nohup：后台运行worker进程
  # locust启动参数说明：
  # -f locustfiles：与master使用相同的压测脚本目录
  # --worker：以工作节点模式启动（负责执行压测任务，无Web UI）
  # --master-host=localhost：指定master节点地址（本地部署，使用localhost）
  # > worker_$i.log：每个worker节点日志独立存储（worker_1.log ~ worker_7.log）
  # 2>&1：错误日志统一写入
  # &：后台运行
  nohup locust -f locustfiles --worker --master-host=localhost > worker_$i.log 2>&1 &
  # 每个worker启动后休眠1秒，避免并发启动导致系统资源瞬间耗尽
  sleep 1
done

# ========== 启动完成提示 ==========
echo "所有 Locust 节点已启动。"