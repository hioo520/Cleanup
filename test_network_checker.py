#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试网络检查和用户配置读取功能
"""

import os
import sys
import logging
import configparser

# 添加主模块路径
sys.path.append('.')

# 尝试导入主模块的NetworkChecker
try:
    from main import NetworkChecker, LogManager
except ImportError as e:
    print(f"导入主模块失败: {e}")
    sys.exit(1)

def test_network_checker():
    """测试网络检查功能"""
    print("=" * 50)
    print("测试网络检查和用户配置读取功能")
    print("=" * 50)
    
    # 初始化日志
    log_manager = LogManager("TestNetworkChecker", logging.INFO)
    logger = log_manager.get_logger()
    
    # 创建网络检查器实例
    network_checker = NetworkChecker(logger)
    
    # 测试读取用户配置
    print("\n1. 测试读取用户配置文件:")
    print("-" * 30)
    usr, password = network_checker.read_user_config()
    
    if usr and password:
        print(f"✓ 成功读取用户配置")
        print(f"  用户: {usr}")
        print(f"  密码: {password}")
    else:
        print("✗ 未能读取用户配置")
    
    # 测试网络请求
    print("\n2. 测试网络请求:")
    print("-" * 30)
    test_urls = ["https://www.baidu.com"]
    result = network_checker.check_multiple_urls(test_urls)
    
    if result:
        print("✓ 网络请求测试成功")
    else:
        print("✗ 网络请求测试失败")
    
    print("\n" + "=" * 50)
    print("测试完成")

if __name__ == "__main__":
    test_network_checker()