# 云主机清理服务 (Cloud Host Cleanup Service)

## 概述

一个专为云主机环境设计的自动化文件清理服务，支持定时清理临时文件、日志文件和缓存文件，帮助维护系统性能和释放磁盘空间。

## 主要功能

- **定时任务调度**: 基于cron表达式的灵活定时任务
- **智能文件清理**: 支持多种过滤规则（时间、类型、排除模式）
- **资源监控**: 实时监控CPU和内存使用，避免系统过载
- **Windows服务**: 可作为Windows服务在后台运行
- **异步处理**: 高效的异步文件扫描和删除
- **配置管理**: 基于YAML的灵活配置

## 系统要求

- Windows 操作系统
- Python 3.8+
- 管理员权限（用于安装Windows服务）

## 依赖说明

### 核心依赖

- **pywin32**: Windows API访问和服务管理
- **PyYAML**: YAML配置文件解析
- **psutil**: 系统资源监控
- **croniter**: Cron表达式解析和调度

### 可选依赖

- **colorlog**: 彩色日志输出
- **jsonschema**: 配置文件验证

## 安装

### 方式一：使用pip安装依赖

```bash
pip install -r requirements.txt
```

### 方式二：使用pyproject.toml

```bash
pip install -e .
```

### 安装可选依赖

```bash
pip install -e .[enhanced]
```

### 开发环境安装

```bash
pip install -e .[dev]
```

## 使用方法

### 控制台模式
```bash
python main.py
```

### 调试模式
```bash
python main.py debug
```

### Windows服务模式

安装服务：
```bash
python main.py install
```

启动服务：
```bash
python main.py start
```

停止服务：
```bash
python main.py stop
```

卸载服务：
```bash
python main.py remove
```

### 创建配置文件
```bash
python main.py --create-config
```

## 配置文件

服务使用 `cloud_host_cleaner.yaml` 配置文件，支持以下配置：

```yaml
service:
  max_cpu_usage: 5.0        # 最大CPU使用率限制
  max_memory_mb: 100        # 最大内存使用限制(MB)
  check_interval: 3         # 检查间隔(秒)
  max_threads: 4            # 最大线程数

schedules:
  - name: "clean_windows_temp"
    cron: "0 2 * * *"        # 每天凌晨2点
    paths:
      - "C:/Windows/Temp/**"
      - "C:/temp/**"
    rules:
      older_than: "7d"       # 清理7天前的文件
      file_types: ["*.tmp", "*.log"]
      exclude_patterns: ["important_*"]
```

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！