@echo off
:: 脚本功能：Windows环境下一键启动Locust分布式压测集群（1个主节点 + 2个工作节点）
:: 适用场景：本地调试分布式压测，快速搭建master-worker集群，支持压测类选择功能

:: ========== 启动Locust主节点（master） ==========
:: start cmd.exe /k：新建CMD窗口并执行命令（/k表示执行后保留窗口）
:: locust启动参数说明：
:: -f locustfiles：指定压测脚本目录为locustfiles（支持目录/单个py文件）
:: --class-picker：启用Web UI的类选择器（可手动选择要执行的压测类）
:: --master：以主节点模式启动（负责任务分发、监控、报告展示）
start cmd.exe /k locust -f locustfiles --class-picker --master

:: ========== 延迟等待（避免worker连接master时主节点未就绪） ==========
:: timeout /t 1 /nobreak：延迟1秒（/t指定时长，/nobreak禁止用户打断）
:: 确保主节点完全启动后，再启动工作节点，避免连接失败
timeout /t 1 /nobreak

:: ========== 启动第1个Locust工作节点（worker） ==========
:: --worker：以工作节点模式启动（负责执行压测任务）
:: --master-host=localhost：指定主节点地址为本地（适配单机分布式调试）
start cmd.exe /k locust -f locustfiles --worker --master-host=localhost

:: ========== 启动第2个Locust工作节点（worker） ==========
:: 启动第二个工作节点，提升压测并发能力（可根据需要增加/减少worker数量）
start cmd.exe /k locust -f locustfiles --worker --master-host=localhost