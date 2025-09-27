# 安装脚本 - 云主机清理服务
# Installation Script for Cloud Host Cleanup Service

# 检查管理员权限
if (-NOT ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator"))
{
    Write-Warning "此脚本需要管理员权限运行"
    Write-Host "请以管理员身份运行PowerShell，然后重新执行此脚本"
    pause
    exit 1
}

Write-Host "云主机清理服务安装程序" -ForegroundColor Green
Write-Host "========================" -ForegroundColor Green

# 检查Python环境
Write-Host "检查Python环境..." -ForegroundColor Yellow
try {
    $pythonVersion = python --version 2>&1
    Write-Host "发现Python: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Error "未找到Python环境，请先安装Python 3.8或更高版本"
    pause
    exit 1
}

# 检查pip
Write-Host "检查pip..." -ForegroundColor Yellow
try {
    $pipVersion = pip --version 2>&1
    Write-Host "发现pip: $pipVersion" -ForegroundColor Green
} catch {
    Write-Error "未找到pip，请确保Python安装正确"
    pause
    exit 1
}

# 安装依赖
Write-Host "安装项目依赖..." -ForegroundColor Yellow
try {
    pip install -r requirements.txt
    Write-Host "依赖安装完成" -ForegroundColor Green
} catch {
    Write-Error "依赖安装失败，请检查网络连接和pip配置"
    pause
    exit 1
}

# 创建配置文件（如果不存在）
if (-not (Test-Path "cloud_host_cleaner.yaml")) {
    Write-Host "创建默认配置文件..." -ForegroundColor Yellow
    python main.py --create-config
    Write-Host "配置文件已创建，请根据需要修改 cloud_host_cleaner.yaml" -ForegroundColor Green
}

# 安装Windows服务
Write-Host "安装Windows服务..." -ForegroundColor Yellow
try {
    python main.py install
    Write-Host "服务安装成功" -ForegroundColor Green
} catch {
    Write-Error "服务安装失败"
    pause
    exit 1
}

# 询问是否立即启动服务
$startService = Read-Host "是否立即启动服务? (Y/N)"
if ($startService -eq "Y" -or $startService -eq "y") {
    try {
        python main.py start
        Write-Host "服务已启动" -ForegroundColor Green
    } catch {
        Write-Error "服务启动失败"
    }
}

Write-Host ""
Write-Host "安装完成！" -ForegroundColor Green
Write-Host "服务管理命令："
Write-Host "  启动服务: python main.py start"
Write-Host "  停止服务: python main.py stop"
Write-Host "  卸载服务: python main.py remove"
Write-Host "  查看帮助: python main.py --help"

pause