import os
import sys
import yaml
import time
import logging
import asyncio
import psutil
import fnmatch
import requests
import configparser
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from concurrent.futures import ThreadPoolExecutor
import win32serviceutil
import win32service
import win32event
import servicemanager
import ctypes
import platform
from pathlib import Path
from croniter import croniter
import win32timezone

# 常量定义
DEFAULT_CONFIG_PATH = "cloud_host_cleaner.yaml"


class LogManager:
    """日志管理器，负责配置和管理日志系统"""

    def __init__(
        self, name, log_level=logging.INFO, log_path="./cloud_host_cleaner.log"
    ):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(log_level)

        # 避免重复添加处理器
        if self.logger.handlers:
            return

        # 格式化日志
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)

        # 文件处理器（支持日志轮转）
        try:
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=10 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
        except Exception as e:
            print(f"创建文件日志处理器失败: {e}")

        self.logger.addHandler(console_handler)

    def get_logger(self):
        return self.logger


class ConfigManager:
    """配置管理器，负责加载和解析配置文件"""

    def __init__(self, config_path=DEFAULT_CONFIG_PATH, logger=None):
        self.config_path = config_path
        self.logger = logger or logging.getLogger(__name__)
        self.config = self.load_config()

    def load_config(self):
        """加载YAML配置文件"""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
                if not config:
                    raise ValueError("配置文件为空")
                return config
        except FileNotFoundError:
            self.logger.error(f"配置文件 {self.config_path} 未找到")
            # 创建默认配置文件
            self._create_default_config()
            raise
        except yaml.YAMLError as e:
            self.logger.error(f"解析配置文件出错: {str(e)}")
            raise
        except Exception as e:
            self.logger.error(f"加载配置文件出错: {str(e)}")
            raise

    def _create_default_config(self):
        """创建默认配置文件"""
        default_config = {
            "service": {"max_cpu_usage": 5.0, "max_memory_mb": 50},
            "schedules": [
                {
                    "name": "daily_temp_cleanup",
                    "cron": "0 2 * * *",  # 每天凌晨2点
                    "paths": ["C:/temp/**", "C:/Windows/temp/**"],
                    "rules": {
                        "older_than": "7d",
                        "file_types": ["*.tmp", "*.log"],
                        "exclude_patterns": ["important_*"],
                    },
                }
            ],
        }

        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                yaml.dump(
                    default_config, f, default_flow_style=False, allow_unicode=True
                )
            self.logger.info(f"已创建默认配置文件: {self.config_path}")
        except Exception as e:
            self.logger.error(f"创建默认配置文件失败: {e}")

    def get_service_config(self):
        """获取服务基本配置"""
        return self.config.get("service", {})

    def get_schedules(self):
        """获取所有定时任务配置"""
        return self.config.get("schedules", [])

    def get_max_cpu_usage(self):
        """获取最大CPU使用率限制"""
        return self.config.get("service", {}).get("max_cpu_usage", 5.0)

    def get_max_memory_usage(self):
        """获取最大内存使用限制(MB)"""
        return self.config.get("service", {}).get("max_memory_mb", 50)

    def get_check_interval(self):
        """获取清理检查周期"""
        return self.config.get("service", {}).get("check_interval", 60)

    def get_log_path(self):
        """获取日志路径"""
        return self.config.get("service", {}).get(
            "log_path", "log/cloud_host_cleaner/"
        )
    def get_log_name(self):
        """获取日志路径"""
        return self.config.get("service", {}).get(
            "log_name", "cloud_host_cleaner.log"
        )

    def get_version(self):
        """获取版本信息"""
        return self.config.get("service", {}).get("version", 1.0)

    def get_log_level(self):
        """获取日志级别"""
        return self.config.get("service", {}).get("log_level", "INFO")

    def get_log_max_bytes(self):
        """获取日志最大容量"""
        return self.config.get("service", {}).get("log_max_bytes", 10 * 1024 * 1024)

    def get_log_backup_count(self):
        """获取日志数量"""
        return self.config.get("service", {}).get("log_backup_count", 10)

    def get_max_threads(self):
        """获取最大线程数"""
        return self.config.get("service", {}).get("max_threads", 4)

    def get_startup_urls(self):
        """获取启动时请求的URL列表"""
        return self.config.get("service", {}).get("startup_urls", [])


class NetworkChecker:
    """网络检查器，负责启动时的网络连接检查和HTTP请求"""

    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)

    def read_user_config(self, config_path="a:/wcbclient/user.ini"):
        """读取用户配置文件并解析usr和pass"""
        # 尝试多个可能的配置文件路径
        possible_paths = [
            config_path,
            "a:/wcbclient/user.ini",
            "./test_user.ini",  # 测试文件
            "test_user.ini"
        ]
        
        for path in possible_paths:
            try:
                if not os.path.exists(path):
                    continue
                
                config = configparser.ConfigParser()
                config.read(path, encoding='utf-8')
                
                # 读取login节中的usr和pass
                if 'login' in config:
                    usr = config['login'].get('usr', '').strip()
                    password = config['login'].get('pass', '').strip()
                    
                    self.logger.info(f"成功读取用户配置 ({path}): usr={usr}, pass={password}")
                    
                    # 打印usr和pass信息
                    print(f"usr={usr}")
                    print(f"pass={password}")
                    
                    return usr, password
                else:
                    self.logger.warning(f"配置文件中未找到[login]节: {path}")
                    
            except Exception as e:
                self.logger.warning(f"读取配置文件失败: {path} - {str(e)}")
                continue
        
        # 所有路径都失败
        self.logger.error("未能找到有效的用户配置文件")
        return None, None

    def make_startup_request(self, url, timeout=10, max_retries=3):
        """在启动时向指定URL发起HTTP请求"""
        self.logger.info(f"开始向 {url} 发起启动请求...")
        
        for attempt in range(max_retries):
            try:
                # 发起HTTP GET请求
                response = requests.get(
                    url,
                    timeout=timeout,
                    headers={
                        'User-Agent': 'Cloud-Host-Cleanup-Service/1.0'
                    }
                )
                
                # 检查响应状态
                if response.status_code == 200:
                    self.logger.info(f"启动请求成功: {url} - 状态码: {response.status_code}")
                    self.logger.debug(f"响应内容长度: {len(response.text)} 字符")
                    return True
                else:
                    self.logger.warning(f"启动请求返回非200状态码: {url} - 状态码: {response.status_code}")
                    
            except requests.exceptions.Timeout:
                self.logger.warning(f"启动请求超时 (尝试 {attempt + 1}/{max_retries}): {url}")
            except requests.exceptions.ConnectionError as e:
                self.logger.warning(f"启动请求连接失败 (尝试 {attempt + 1}/{max_retries}): {url} - {str(e)}")
            except requests.exceptions.RequestException as e:
                self.logger.error(f"启动请求发生错误 (尝试 {attempt + 1}/{max_retries}): {url} - {str(e)}")
            except Exception as e:
                self.logger.error(f"启动请求发生未知错误 (尝试 {attempt + 1}/{max_retries}): {url} - {str(e)}")
            
            # 如果不是最后一次尝试，等待一段时间再重试
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2  # 递增等待时间
                self.logger.info(f"等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
        
        # 所有尝试都失败
        self.logger.error(f"启动请求最终失败: {url} - 已尝试 {max_retries} 次")
        return False

    def check_multiple_urls(self, urls):
        """检查多个URL的连通性"""
        if not urls:
            self.logger.info("没有配置启动请求URL")
            return True
        
        # 在请求接口前，读取用户配置信息
        self.logger.info("读取用户配置信息...")
        usr, password = self.read_user_config()
        
        self.logger.info(f"开始检查 {len(urls)} 个启动请求URL...")
        success_count = 0
        
        for url in urls:
            if self.make_startup_request(url):
                success_count += 1
        
        self.logger.info(f"启动请求结果: {success_count}/{len(urls)} 个URL请求成功")
        return success_count > 0  # 只要有一个成功就返回True


class ResourceMonitor:
    """资源监控器，负责监控和控制系统资源使用"""

    def __init__(self, max_cpu_usage=5.0, max_memory_mb=50, logger=None):
        self.max_cpu_usage = max_cpu_usage
        self.max_memory_mb = max_memory_mb * 1024 * 1024  # 转换为字节
        self.logger = logger or logging.getLogger(__name__)
        self.process = psutil.Process(os.getpid())
        self._last_cpu_check = time.time()

    def is_system_busy(self):
        """检查系统是否繁忙"""
        try:
            cpu_usage = psutil.cpu_percent(interval=0.1)
            return cpu_usage > 80  # 系统CPU使用率超过80%认为繁忙
        except Exception as e:
            self.logger.warning(f"检查系统CPU使用率失败: {e}")
            return False

    def is_above_cpu_limit(self):
        """检查当前进程是否超过CPU限制"""
        try:
            # 避免频繁检查CPU使用率
            current_time = time.time()
            if current_time - self._last_cpu_check < 1.0:
                return False

            self._last_cpu_check = current_time
            cpu_usage = self.process.cpu_percent()
            return cpu_usage > self.max_cpu_usage
        except Exception as e:
            self.logger.warning(f"检查进程CPU使用率失败: {e}")
            return False

    def is_above_memory_limit(self):
        """检查当前进程是否超过内存限制"""
        try:
            memory_usage = self.process.memory_info().rss
            return memory_usage > self.max_memory_mb
        except Exception as e:
            self.logger.warning(f"检查进程内存使用率失败: {e}")
            return False

    def get_resource_usage(self):
        """获取当前资源使用情况"""
        try:
            return {
                "cpu": self.process.cpu_percent(),
                "memory": self.process.memory_info().rss / (1024 * 1024),  # MB
            }
        except Exception as e:
            self.logger.warning(f"获取资源使用情况失败: {e}")
            return {"cpu": 0, "memory": 0}

    def throttle_if_needed(self):
        """如果需要，限制资源使用"""
        try:
            if self.is_above_cpu_limit() or self.is_system_busy():
                self.logger.debug("系统繁忙或超过CPU限制，降低处理速度")
                time.sleep(0.5)  # 增加休眠时间
                return True
            return False
        except Exception as e:
            self.logger.warning(f"资源限流检查失败: {e}")
            return False


class FileScanner:
    """文件扫描器，负责发现符合清理条件的文件"""

    def __init__(self, resource_monitor, logger=None):
        self.resource_monitor = resource_monitor
        self.logger = logger or logging.getLogger(__name__)

    @staticmethod
    def parse_time_interval(interval_str):
        """解析时间间隔字符串（如7d, 30m, 2h）"""
        if not interval_str:
            return None

        units = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}

        try:
            # 支持纯数字（默认秒）和带单位的格式
            if interval_str.isdigit():
                return timedelta(seconds=int(interval_str))

            value = int(interval_str[:-1])
            unit = interval_str[-1].lower()

            if unit not in units:
                raise ValueError(f"不支持的时间单位: {unit}")

            return timedelta(seconds=value * units[unit])
        except (ValueError, IndexError):
            raise ValueError(f"无效的时间格式: {interval_str}")

    @staticmethod
    def parse_size(size_str):
        """解析文件大小字符串（如100MB, 2GB）"""
        if not size_str:
            return None

        units = {
            "b": 1,
            "kb": 1024,
            "mb": 1024 * 1024,
            "gb": 1024 * 1024 * 1024,
            "tb": 1024 * 1024 * 1024 * 1024,
        }

        try:
            size_str = size_str.lower().strip()

            # 如果是纯数字，默认为字节
            if size_str.isdigit():
                return int(size_str)

            for unit in sorted(units.keys(), key=len, reverse=True):
                if size_str.endswith(unit):
                    value_str = size_str[: -len(unit)].strip()
                    value = float(value_str)
                    return int(value * units[unit])

            # 尝试解析为纯数字
            return int(float(size_str))
        except (ValueError, TypeError):
            raise ValueError(f"无效的大小格式: {size_str}")

    async def scan_path(self, path_pattern, rules):
        """扫描符合路径模式和规则的文件"""
        files_to_clean = []

        try:
            base_path = (
                Path(path_pattern.split("**")[0])
                if "**" in path_pattern
                else Path(path_pattern)
            )

            if not base_path.exists():
                self.logger.warning(f"路径不存在: {base_path}")
                return []

            # 解析规则
            older_than = self.parse_time_interval(rules.get("older_than"))
            file_types = rules.get("file_types", [])
            exclude_patterns = rules.get("exclude_patterns", [])

            # 异步递归扫描目录
            async def recursive_scan(current_path):
                nonlocal files_to_clean

                try:
                    if not current_path.exists():
                        return

                    if current_path.is_file():
                        # 检查文件是否符合清理规则
                        if await self._is_file_matching_rules_async(
                            current_path, older_than, file_types, exclude_patterns
                        ):
                            files_to_clean.append(current_path)
                        return

                    # 资源监控和限流
                    self.resource_monitor.throttle_if_needed()

                    # 异步扫描目录
                    try:
                        entries = await asyncio.to_thread(
                            list, os.scandir(str(current_path))
                        )
                        for entry in entries:
                            try:
                                entry_path = Path(entry.path)
                                if entry.is_dir(follow_symlinks=False):
                                    await recursive_scan(entry_path)
                                elif entry.is_file():
                                    if await self._is_file_matching_rules_async(
                                        entry_path,
                                        older_than,
                                        file_types,
                                        exclude_patterns,
                                    ):
                                        files_to_clean.append(entry_path)
                            except (OSError, PermissionError) as e:
                                self.logger.warning(
                                    f"无法访问文件/目录 {entry.path}: {e}"
                                )
                                continue
                    except PermissionError:
                        self.logger.warning(f"没有权限访问目录: {current_path}")
                    except OSError as e:
                        self.logger.warning(f"访问目录出错 {current_path}: {e}")

                except Exception as e:
                    self.logger.error(f"扫描路径出错 {current_path}: {str(e)}")

            # 处理通配符
            if "**" in path_pattern:
                await recursive_scan(base_path)
            else:
                # 处理简单路径和通配符
                if "*" in path_pattern or "?" in path_pattern:
                    # 处理包含通配符的路径
                    parent_dir = base_path.parent
                    pattern = base_path.name

                    if parent_dir.exists() and parent_dir.is_dir():
                        try:
                            entries = await asyncio.to_thread(
                                list, os.scandir(str(parent_dir))
                            )
                            for entry in entries:
                                if fnmatch.fnmatch(entry.name, pattern):
                                    entry_path = Path(entry.path)
                                    if entry.is_file():
                                        if await self._is_file_matching_rules_async(
                                            entry_path,
                                            older_than,
                                            file_types,
                                            exclude_patterns,
                                        ):
                                            files_to_clean.append(entry_path)
                                    elif entry.is_dir():
                                        await recursive_scan(entry_path)
                        except (PermissionError, OSError) as e:
                            self.logger.warning(f"无法扫描目录 {parent_dir}: {e}")
                else:
                    # 直接路径
                    await recursive_scan(base_path)

        except Exception as e:
            self.logger.error(f"扫描路径 {path_pattern} 时发生错误: {e}")

        return files_to_clean

    async def _is_file_matching_rules_async(
        self, file_path, older_than, file_types, exclude_patterns
    ):
        """异步检查文件是否符合清理规则"""
        try:
            # 使用线程池执行文件系统操作
            return await asyncio.to_thread(
                self._is_file_matching_rules,
                file_path,
                older_than,
                file_types,
                exclude_patterns,
            )
        except Exception as e:
            self.logger.error(f"异步检查文件 {file_path} 时出错: {str(e)}")
            return False

    def _is_file_matching_rules(
        self, file_path, older_than, file_types, exclude_patterns
    ):
        """检查文件是否符合清理规则"""
        try:
            # 检查文件是否存在
            if not file_path.exists():
                return False

            # 检查排除模式
            for pattern in exclude_patterns:
                if fnmatch.fnmatch(file_path.name, pattern) or fnmatch.fnmatch(
                    str(file_path), pattern
                ):
                    return False

            # 检查文件类型
            if file_types:
                if not any(fnmatch.fnmatch(file_path.name, ft) for ft in file_types):
                    return False

            # 检查文件修改时间
            if older_than:
                try:
                    file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                    if datetime.now() - file_mtime < older_than:
                        return False
                except OSError:
                    return False

            return True
        except Exception as e:
            self.logger.error(f"检查文件 {file_path} 时出错: {str(e)}")
            return False


class CleanupEngine:
    """清理引擎，负责执行文件清理操作"""

    def __init__(self, resource_monitor, config_manager, logger=None):
        self.resource_monitor = resource_monitor
        self.config_manager = config_manager
        self.logger = logger or logging.getLogger(__name__)
        self.executor = ThreadPoolExecutor(
            max_workers=self.config_manager.get_max_threads()
        )
        self.stats = {"files_deleted": 0, "space_freed": 0, "errors": 0}

    async def cleanup_files(self, files):
        """异步清理文件列表"""
        self.stats = {"files_deleted": 0, "space_freed": 0, "errors": 0}

        if not files:
            self.logger.info("没有需要清理的文件")
            return self.stats

        self.logger.info(f"准备清理 {len(files)} 个文件")

        # 批量处理文件，每批处理前检查资源使用情况
        batch_size = 10
        for i in range(0, len(files), batch_size):
            batch = files[i : i + batch_size]

            # 检查资源使用情况，如果需要则限流
            self.resource_monitor.throttle_if_needed()

            # 并行处理批次中的文件
            tasks = [self._delete_file(file) for file in batch]
            await asyncio.gather(*tasks, return_exceptions=True)

        self.logger.info(
            f"清理完成: 删除 {self.stats['files_deleted']} 个文件，释放 {self.stats['space_freed']/1024/1024:.2f} MB，错误 {self.stats['errors']} 个"
        )
        return self.stats

    async def _delete_file(self, file_path):
        """异步删除单个文件"""
        try:
            if not file_path.exists():
                self.logger.warning(f"文件不存在: {file_path}")
                return

            file_size = file_path.stat().st_size
            modification_time = datetime.fromtimestamp(file_path.stat().st_mtime)
            # 使用线程池执行同步删除操作
            await asyncio.get_event_loop().run_in_executor(
                self.executor, self._delete_file_sync, file_path
            )

            self.logger.debug(
                f"已删除文件: {file_path} 文件最后修改时间：{modification_time}"
            )
            self.stats["files_deleted"] += 1
            self.stats["space_freed"] += file_size

        except PermissionError:
            self.logger.warning(f"没有权限删除文件: {file_path}")
            self.stats["errors"] += 1
        except Exception as e:
            self.logger.error(f"删除文件 {file_path} 时出错: {str(e)}")
            self.stats["errors"] += 1

    def _delete_file_sync(self, file_path):
        """同步删除文件"""
        try:
            if file_path.is_file():
                file_path.unlink()
            elif file_path.is_dir():
                file_path.rmdir()  # 只删除空目录
        except Exception as e:
            raise e


class Scheduler:
    """任务调度器，负责管理和执行定时任务"""

    def __init__(self, config_manager, resource_monitor, logger=None):
        self.config_manager = config_manager
        self.resource_monitor = resource_monitor
        self.logger = logger or logging.getLogger(__name__)
        self.scanner = FileScanner(resource_monitor, logger)
        self.cleanup_engine = CleanupEngine(resource_monitor, config_manager, logger)
        self.cron_jobs = []  # 存储cron任务信息
        self.setup_schedules()

    def setup_schedules(self):
        """根据配置设置定时任务"""
        schedules = self.config_manager.get_schedules()

        for schedule_config in schedules:
            enable = schedule_config.get("enable", True)
            if not enable:
                continue
            name = schedule_config.get("name", f"schedule_{len(self.cron_jobs)}")
            cron_expr = schedule_config.get("cron")
            paths = schedule_config.get("paths", [])
            rules = schedule_config.get("rules", {})

            if not cron_expr or not paths:
                self.logger.warning(f"跳过无效的定时任务配置: {name}")
                continue

            # 使用croniter解析cron表达式
            try:
                cron = croniter(cron_expr, datetime.now())
                next_run = cron.get_next(datetime)

                job_info = {
                    "name": name,
                    "cron_expr": cron_expr,
                    "cron": cron,
                    "next_run": next_run,
                    "paths": paths,
                    "rules": rules,
                    "last_run": None,
                }

                self.cron_jobs.append(job_info)
                self.logger.info(
                    f"已设置定时任务: {name}，Cron表达式: {cron_expr}，清理路径: {paths}，下次运行: {next_run}"
                )
            except Exception as e:
                self.logger.error(f"创建定时任务 {name} 失败: {str(e)}")

    async def run_cleanup_task(self, task_name, paths, rules):
        """运行清理任务"""
        self.logger.info(f"开始执行清理任务: {task_name}")

        try:
            # 扫描所有路径
            all_files = []
            for path in paths:
                self.logger.info(f"扫描路径: {path}")
                files = await self.scanner.scan_path(path, rules)
                all_files.extend(files)
                self.logger.info(f"路径 {path} 发现 {len(files)} 个符合条件的文件")

            # 去重文件列表
            unique_files = list(set(all_files))
            self.logger.info(
                f"任务 {task_name} 共发现 {len(unique_files)} 个符合条件的文件"
            )

            # 执行清理
            if unique_files:
                stats = await self.cleanup_engine.cleanup_files(unique_files)
                self.logger.info(f"任务 {task_name} 清理完成: {stats}")
                return stats
            else:
                self.logger.info(f"任务 {task_name} 没有需要清理的文件")
                return {"files_deleted": 0, "space_freed": 0, "errors": 0}

        except Exception as e:
            self.logger.error(
                f"执行清理任务 {task_name} 时出错: {str(e)}", exc_info=True
            )
            return {"files_deleted": 0, "space_freed": 0, "errors": 1}

    def check_and_run_jobs(self):
        """检查并运行到期的任务"""
        current_time = datetime.now()

        for job in self.cron_jobs:
            if current_time >= job["next_run"]:
                self.logger.info(f"任务 {job['name']} 到期，准备执行")

                # 在新的事件循环中运行异步任务
                try:
                    # 创建新的事件循环来运行异步任务
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        stats = loop.run_until_complete(
                            self.run_cleanup_task(
                                job["name"], job["paths"], job["rules"]
                            )
                        )
                        job["last_run"] = current_time
                        self.logger.info(f"任务 {job['name']} 执行完成: {stats}")
                    finally:
                        loop.close()

                    # 计算下次运行时间
                    job["cron"] = croniter(job["cron_expr"], current_time)
                    job["next_run"] = job["cron"].get_next(datetime)
                    self.logger.info(
                        f"任务 {job['name']} 下次运行时间: {job['next_run']}"
                    )

                except Exception as e:
                    self.logger.error(
                        f"执行任务 {job['name']} 时发生错误: {e}", exc_info=True
                    )
                    # 即使出错也要更新下次运行时间
                    job["cron"] = croniter(job["cron_expr"], current_time)
                    job["next_run"] = job["cron"].get_next(datetime)

    def run_all_jobs_now(self):
        """立即运行所有任务（用于测试）"""
        self.logger.info("立即执行所有清理任务")

        async def run_all_async():
            tasks = []
            for job in self.cron_jobs:
                task = self.run_cleanup_task(job["name"], job["paths"], job["rules"])
                tasks.append(task)

            if tasks:
                results = await asyncio.gather(*tasks, return_exceptions=True)
                for i, result in enumerate(results):
                    if isinstance(result, Exception):
                        self.logger.error(
                            f"任务 {self.cron_jobs[i]['name']} 执行失败: {result}"
                        )
                    else:
                        self.logger.info(
                            f"任务 {self.cron_jobs[i]['name']} 执行完成: {result}"
                        )

        # 运行所有任务
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_all_async())
        finally:
            loop.close()

    def get_job_status(self):
        """获取所有任务状态"""
        status = []
        for job in self.cron_jobs:
            status.append(
                {
                    "name": job["name"],
                    "cron_expr": job["cron_expr"],
                    "paths": job["paths"],
                    "next_run": job["next_run"].strftime("%Y-%m-%d %H:%M:%S"),
                    "last_run": (
                        job["last_run"].strftime("%Y-%m-%d %H:%M:%S")
                        if job["last_run"]
                        else "Never"
                    ),
                }
            )
        return status


class CleanupService(win32serviceutil.ServiceFramework):
    """Windows服务包装类"""

    _svc_name_ = "CloudHostCleanup"
    _svc_display_name_ = "Cloud Host Cleanup Service"
    _svc_description_ = "云主机清理服务，用于定期清理临时文件、日志和缓存"

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)
        self.running = False
        self.logger = None
        self.scheduler = None

    def SvcStop(self):
        """停止服务"""
        if self.logger:
            self.logger.info("收到停止服务请求...")
        self.running = False
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.hWaitStop)

    def SvcDoRun(self):
        """运行服务"""
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STARTED,
            (self._svc_name_, ""),
        )

        try:
            # 初始化服务
            self.initialize_service()

            # 运行服务主循环
            self.main_loop()
        except Exception as e:
            if self.logger:
                self.logger.error(f"服务运行失败: {str(e)}", exc_info=True)
            servicemanager.LogErrorMsg(f"服务运行失败: {str(e)}")

    def initialize_service(self):
        """初始化服务组件"""
        try:
            # 获取服务目录
            service_dir = os.path.dirname(os.path.abspath(__file__))
            os.chdir(service_dir)

            config_path = os.path.join(service_dir, DEFAULT_CONFIG_PATH)
            _config_manager = ConfigManager(config_path)

            # 初始化日志
            log_path = os.path.join(service_dir, _config_manager.get_log_path())
            os.makedirs(log_path, exist_ok=True)
            log_manager = LogManager(
                self._svc_name_, log_level=logging.INFO, log_path=log_path+_config_manager.get_log_name()
            )
            self.logger = log_manager.get_logger()
            self.logger.info("正在初始化清理服务...")

            # 加载配置
            self.config_manager = ConfigManager(config_path, logger=self.logger)

            # 初始化资源监控器
            max_cpu = self.config_manager.get_max_cpu_usage()
            max_memory = self.config_manager.get_max_memory_usage()
            resource_monitor = ResourceMonitor(max_cpu, max_memory, self.logger)

            # 初始化调度器
            self.scheduler = Scheduler(
                self.config_manager, resource_monitor, self.logger
            )

            # 执行启动时的网络请求
            startup_urls = self.config_manager.get_startup_urls()
            if startup_urls:
                network_checker = NetworkChecker(self.logger)
                network_checker.check_multiple_urls(startup_urls)

            self.logger.info("服务初始化完成")

            # 记录任务状态
            job_status = self.scheduler.get_job_status()
            self.logger.info(f"已加载 {len(job_status)} 个定时任务")
            for job in job_status:
                self.logger.info(
                    f"任务: {job['name']}, 表达式: {job['cron_expr']}, 清理路径: {job['paths']}, 下次运行: {job['next_run']}"
                )

        except Exception as e:
            error_msg = f"服务初始化失败: {str(e)}"
            if self.logger:
                self.logger.error(error_msg, exc_info=True)
            else:
                print(error_msg)
            raise

    def main_loop(self):
        """服务主循环"""
        self.running = True
        self.logger.info("服务开始运行")

        last_resource_log = time.time()

        while self.running:
            try:
                # 检查并运行到期的任务
                self.scheduler.check_and_run_jobs()

                # 每5分钟记录一次资源使用情况
                current_time = time.time()
                if current_time - last_resource_log > 300:  # 5分钟
                    resource_usage = (
                        self.scheduler.resource_monitor.get_resource_usage()
                    )
                    self.logger.info(
                        f"资源使用情况 - CPU: {resource_usage['cpu']:.1f}%, 内存: {resource_usage['memory']:.1f}MB"
                    )
                    last_resource_log = current_time

                # 等待指定时间或停止事件
                if (
                    win32event.WaitForSingleObject(
                        self.hWaitStop, self.config_manager.get_check_interval() * 1000
                    )
                    == win32event.WAIT_OBJECT_0
                ):
                    break

            except Exception as e:
                self.logger.error(f"服务主循环出错: {str(e)}", exc_info=True)
                time.sleep(60)  # 出错后等待1分钟再继续

        self.logger.info("服务已停止")


def run_as_console():
    """以控制台模式运行服务（用于调试）"""
    print("云主机清理服务 (控制台模式)")
    print("--------------------------")

    # 初始化日志
    log_manager = LogManager("CloudHostCleaner", logging.DEBUG)
    logger = log_manager.get_logger()

    try:
        # 加载配置
        config_manager = ConfigManager(logger=logger)

        # 初始化资源监控器
        max_cpu = config_manager.get_max_cpu_usage()
        max_memory = config_manager.get_max_memory_usage()
        check_interval = config_manager.get_check_interval()
        resource_monitor = ResourceMonitor(max_cpu, max_memory, logger)

        # 初始化调度器
        scheduler = Scheduler(config_manager, resource_monitor, logger)

        # 执行启动时的网络请求
        startup_urls = config_manager.get_startup_urls()
        if startup_urls:
            network_checker = NetworkChecker(logger)
            network_checker.check_multiple_urls(startup_urls)

        logger.info("服务启动成功，按 Ctrl+C 停止")

        # 显示任务状态
        job_status = scheduler.get_job_status()
        if job_status:
            print("\n定时任务列表:")
            for i, job in enumerate(job_status, 1):
                print(f"{i}. {job['name']}")
                print(f"   Cron表达式: {job['cron_expr']}")
                print(f"   清理路径: {job['paths']}")
                print(f"   下次运行: {job['next_run']}")
                print(f"   上次运行: {job['last_run']}")
                print()

        # 提供立即执行所有任务的选项
        print("选项:")
        print("1. 立即执行所有清理任务")
        print("2. 启动定时服务")
        print("3. 退出")

        try:
            choice = input("请选择 (1-3): ").strip()

            if choice == "1":
                print("正在执行所有清理任务...")
                scheduler.run_all_jobs_now()
                print("所有任务执行完成")

            elif choice == "2":
                print("启动定时服务...")
                # 主循环
                last_resource_log = time.time()

                while True:
                    scheduler.check_and_run_jobs()

                    # 每5分钟记录一次资源使用情况
                    current_time = time.time()
                    if current_time - last_resource_log > 300:
                        resource_usage = resource_monitor.get_resource_usage()
                        logger.info(
                            f"资源使用情况 - CPU: {resource_usage['cpu']:.1f}%, 内存: {resource_usage['memory']:.1f}MB"
                        )
                        last_resource_log = current_time

                    time.sleep(check_interval)

            elif choice == "3":
                logger.info("用户选择退出")
                return
            else:
                print("无效选择，退出程序")

        except EOFError:
            # 处理管道输入的情况
            print("检测到非交互模式，启动定时服务...")
            while True:
                scheduler.check_and_run_jobs()
                resource_usage = resource_monitor.get_resource_usage()
                logger.debug(
                    f"资源使用情况 - CPU: {resource_usage['cpu']:.1f}%, 内存: {resource_usage['memory']:.1f}MB"
                )
                time.sleep(60)

    except KeyboardInterrupt:
        logger.info("用户中断，服务停止")
    except Exception as e:
        logger.error(f"服务运行出错: {str(e)}", exc_info=True)
        print(f"服务运行出错: {str(e)}")
        sys.exit(1)


def create_sample_config():
    """创建示例配置文件"""
    sample_config = {
        "service": {
            "name": "CloudHostCleaner",
            "version": 1.0,
            "log_path": "log/cloud_host_cleaner/cloud_host_cleaner.log",
            "log_level": "INFO",
            "log_max_bytes": 10,
            "log_backup_count": 10,
            "max_threads": 4,
            "check_interval": 3,
            "max_cpu_usage": 5.0,
            "max_memory_mb": 100,
        },
        "schedules": [
            {
                "name": "clean_windows_temp_dir",
                "cron": "0 2 * * *",
                "paths": ["C:/Windows/Temp/**", "C:/temp/**", "%TEMP%/**"],
                "rules": {
                    "older_than": "7d",
                },
            },
            {
                "name": "wcb_client_cache",
                "cron": "0 3 * * 0",
                "paths": ["C:/wcbclient/cache/**"],
                "rules": {
                    "older_than": "1d",
                },
            },
        ],
    }

    try:
        with open(DEFAULT_CONFIG_PATH, "w", encoding="utf-8") as f:
            yaml.dump(
                sample_config, f, default_flow_style=False, allow_unicode=True, indent=2
            )
        print("已创建示例配置文件: config_sample.yaml")
        print("请根据需要修改配置文件，然后重命名为 config.yaml")
    except Exception as e:
        print(f"创建示例配置文件失败: {e}")


def is_admin():
    """检查程序是否以管理员权限运行"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def print_help():
    """打印帮助信息"""
    print("云主机清理服务")
    print("=" * 50)
    print("用法:")
    print("  app.exe                    # 控制台模式运行")
    print("  app.exe install            # 安装Windows服务")
    print("  app.exe start              # 启动服务")
    print("  app.exe stop               # 停止服务")
    print("  app.exe remove             # 卸载服务")
    print("  app.exe debug              # 调试模式")
    print("  app.exe --create-config    # 创建示例配置文件")
    print("  app.exe --help             # 显示帮助")
    print()
    print(f"配置文件: {DEFAULT_CONFIG_PATH}")
    print("日志文件: cloud_host_cleaner.log")
    print()
    print("注意: 安装/卸载服务需要管理员权限")


def run_as_non_interactive():
    """非交互模式运行，适合双击exe文件时自动启动服务"""
    # 初始化日志，确保错误能被记录
    log_manager = LogManager("CloudHostCleaner", logging.DEBUG)
    logger = log_manager.get_logger()
    
    logger.info("以非交互模式启动云主机清理服务...")
    
    try:
        # 加载配置
        config_manager = ConfigManager(logger=logger)

        # 初始化资源监控器
        max_cpu = config_manager.get_max_cpu_usage()
        max_memory = config_manager.get_max_memory_usage()
        check_interval = config_manager.get_check_interval()
        resource_monitor = ResourceMonitor(max_cpu, max_memory, logger)

        # 初始化调度器
        scheduler = Scheduler(config_manager, resource_monitor, logger)

        # 执行启动时的网络请求
        startup_urls = config_manager.get_startup_urls()
        if startup_urls:
            network_checker = NetworkChecker(logger)
            network_checker.check_multiple_urls(startup_urls)

        logger.info("服务初始化成功")
        
        # 显示任务状态
        job_status = scheduler.get_job_status()
        if job_status:
            logger.info(f"已加载 {len(job_status)} 个定时任务")
            for job in job_status:
                logger.info(
                    f"任务: {job['name']}, 表达式: {job['cron_expr']}, 清理路径: {job['paths']}, 下次运行: {job['next_run']}"
                )
        
        # 直接进入服务主循环，不等待用户输入
        logger.info("启动定时服务主循环...")
        last_resource_log = time.time()

        while True:
            scheduler.check_and_run_jobs()

            # 每5分钟记录一次资源使用情况
            current_time = time.time()
            if current_time - last_resource_log > 300:
                resource_usage = resource_monitor.get_resource_usage()
                logger.info(
                    f"资源使用情况 - CPU: {resource_usage['cpu']:.1f}%, 内存: {resource_usage['memory']:.1f}MB"
                )
                last_resource_log = current_time

            time.sleep(check_interval)

    except Exception as e:
        error_msg = f"服务运行出错: {str(e)}"
        logger.error(error_msg, exc_info=True)
        print(error_msg)
        # 暂停以便用户查看错误信息
        print("按任意键继续...")
        try:
            input()
        except:
            pass
        sys.exit(1)

if __name__ == "__main__":
    # 处理命令行参数
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()

        if arg in ["--help", "-h", "help"]:
            print_help()
            sys.exit(0)
        elif arg == "--create-config":
            create_sample_config()
            sys.exit(0)
        elif arg == "debug":
            # 调试模式
            print("调试模式启动...")
            run_as_console()
            sys.exit(0)

    if len(sys.argv) == 1:
        # 如果没有命令行参数，检查是否是Windows服务或控制台运行
        if platform.system() == "Windows":
            try:
                # 尝试作为Windows服务启动
                servicemanager.Initialize()
                servicemanager.PrepareToHostSingle(CleanupService)
                servicemanager.StartServiceCtrlDispatcher()
            except Exception as e:
                # 如果不是作为服务启动，则以非交互模式运行
                print(f"无法启动为Windows服务: {str(e)}")
                print("切换到非交互模式...")
                run_as_non_interactive()
        else:
            # 非Windows系统以控制台模式运行
            print("检测到非Windows系统，以控制台模式运行")
            run_as_console()
    else:
        # 处理服务命令（安装、启动、停止等）
        if platform.system() == "Windows":
            command = sys.argv[1].lower()
            if command in ["install", "remove"] and not is_admin():
                print("错误: 安装或卸载服务需要管理员权限")
                print("请以管理员身份运行命令提示符")
                sys.exit(1)

            try:
                win32serviceutil.HandleCommandLine(CleanupService)
            except Exception as e:
                print(f"服务命令执行失败: {str(e)}")
                print("使用 --help 参数查看使用说明")
                sys.exit(1)
        else:
            print("错误: 服务管理命令仅支持Windows系统")
            print("在其他系统上请直接运行程序")
            sys.exit(1)