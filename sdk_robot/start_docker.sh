#!/bin/bash
# 脚本功能：一键启动Locust分布式压测集群（1个Master节点 + 6个Worker节点）
# 注意：脚本使用bash解释器，需确保系统有bash环境

# 调整系统文件描述符限制（提高到100000）
# 解决高并发压测时"too many open files"错误，提升Locust最大并发能力
ulimit -n 100000

# ====================== 启动Master节点 ======================
# 打印启动提示，便于查看执行进度
echo "启动 Locust master..."

# nohup：后台运行进程，不受终端关闭影响
# locust：Locust核心命令
# -f locustfiles：指定压测脚本目录（locustfiles下的所有.py脚本）
# --web-port=8089：Master节点Web UI端口（默认8089）
# --master-bind-port=5557：Master绑定的端口（供Worker连接，默认5557）
# --class-picker：Web UI中显示可选择的任务类（手动选择压测任务）
# --master：以Master模式启动
# > master.log：标准输出重定向到master.log
# 2>&1：标准错误重定向到标准输出（与日志合并）
# &：后台运行进程
nohup locust -f locustfiles --web-port=8089 --master-bind-port=5557 --class-picker --master > master.log 2>&1 &

# 等待Master节点完全启动（4秒）
# 避免Worker节点连接时Master还未就绪，导致连接失败
sleep 4

# ====================== 启动Worker节点 ======================
# 循环启动6个Worker节点（i从1到6）
for i in {1..6}; do
  # 打印当前启动的Worker序号，便于日志排查
  echo "启动 Locust worker $i..."

  # nohup：后台运行Worker进程
  # -f locustfiles：与Master使用相同的压测脚本目录
  # --web-port=8089：Worker无需Web UI，此参数仅保持与Master一致（无实际作用）
  # --master-port=5557：指定Master节点的端口（需与Master的--master-bind-port一致）
  # --worker：以Worker模式启动
  # --master-host=localhost：指定Master节点地址（本地部署填localhost，分布式填Master的IP）
  # > worker_$i.log：每个Worker的日志单独输出（worker_1.log、worker_2.log等）
  # 2>&1：标准错误合并到日志
  # &：后台运行
  nohup locust -f locustfiles --web-port=8089 --master-port=5557 --worker --master-host=localhost > worker_$i.log 2>&1 &

  # 每个Worker启动间隔1秒
  # 避免同时启动多个Worker导致系统资源瞬间耗尽，降低启动失败概率
  sleep 1
done

# 打印启动完成提示，告知用户集群已就绪
echo "所有 Locust 节点已启动。"