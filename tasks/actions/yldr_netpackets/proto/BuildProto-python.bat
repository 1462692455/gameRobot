@echo off
:: 关闭命令回显（仅显示自定义输出）
:: 脚本功能：自动化构建Protobuf协议文件，包含3个核心步骤：
:: 1. 自动修改proto文件（添加package声明）
:: 2. 编译proto文件生成Python代码
:: 3. 生成协议名-ID映射的Defines.py文件

:: 打印脚本开始提示
@echo protocol file generator...

:: ========== 路径配置 ==========
:: 获取当前脚本所在目录的绝对路径（%~dp0表示脚本所在目录，包含末尾反斜杠）
set "PROTO_DIR=%~dp0"
:: 移除路径末尾的反斜杠（避免路径拼接时出现双反斜杠）
set "PROTO_DIR=%PROTO_DIR:~0,-1%"
:: 进入proto文件所在目录
cd "%PROTO_DIR%"
:: 进入上级目录（用于指定Python代码输出目录）
cd ..
:: 将上级目录路径保存到变量（Python代码输出根目录）
set "PARENT_DIR=%cd%"
:: 切回proto文件目录，准备后续操作
cd %PROTO_DIR%

:: ========== 第一步：自动修改proto文件 ==========
:: 打印当前操作提示
@echo modify proto files...
:: 执行Python脚本，为proto文件添加package声明（避免命名冲突）
python modifyProto.py

:: ========== 第二步：编译proto文件生成Python代码 ==========
:: 递归遍历当前目录及子目录下的所有.proto文件
for /r %%i in (*.proto) do (
    :: 排除OP.proto和Const.proto（这两个文件不需要编译为Python代码）
    if not "%%~ni"=="OP" if not "%%~ni"=="Const" (
        :: 打印当前编译的proto文件名
        @echo general %%~ni.proto
        :: 调用protoc编译器编译proto文件：
        :: --proto_path：指定proto文件的根目录（导入路径）
        :: --python_out：指定生成的Python代码输出目录（上级目录）
        :: "%%i"：当前遍历到的proto文件完整路径
        protoc --proto_path="%PROTO_DIR%" --python_out="%PARENT_DIR%" "%%i"
    )
)

:: ========== 第三步：生成协议映射文件 ==========
:: 打印当前操作提示
@echo generate python Defines.py...
:: 执行Python脚本，生成PACKET_DEFINE/ID_DEFINE映射字典（协议名↔ID）
python exportDefines.py

:: ========== 构建完成 ==========
:: 打印完成提示
@echo done!