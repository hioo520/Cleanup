"""
云主机清理服务安装配置
Cloud Host Cleanup Service Setup Configuration
"""

from setuptools import setup, find_packages
import os

# 读取README文件
def read_readme():
    with open("README.md", "r", encoding="utf-8") as fh:
        return fh.read()

# 读取requirements文件
def read_requirements():
    with open("requirements.txt", "r", encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="cloud-host-cleanup-service",
    version="1.0.0",
    author="Your Name",
    author_email="your.email@example.com",
    description="云主机清理服务，用于定期清理临时文件、日志和缓存",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/cloud-host-cleanup-service",
    
    # 包配置
    py_modules=["main"],
    packages=find_packages(),
    
    # 依赖配置
    install_requires=read_requirements(),
    
    # Python版本要求
    python_requires=">=3.8",
    
    # 分类信息
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: System Administrators",
        "License :: OSI Approved :: MIT License",
        "Operating System :: Microsoft :: Windows",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: System :: Systems Administration",
        "Topic :: System :: Archiving :: Backup",
        "Topic :: Utilities",
    ],
    
    # 关键词
    keywords="cleanup service windows file-management automation",
    
    # 项目URLs
    project_urls={
        "Bug Reports": "https://github.com/yourusername/cloud-host-cleanup-service/issues",
        "Source": "https://github.com/yourusername/cloud-host-cleanup-service",
        "Documentation": "https://github.com/yourusername/cloud-host-cleanup-service/wiki",
    },
    
    # 入口点
    entry_points={
        "console_scripts": [
            "cloud-cleanup=main:main",
        ],
    },
    
    # 包含的数据文件
    include_package_data=True,
    package_data={
        "": ["*.yaml", "*.yml", "*.md", "*.txt"],
    },
    
    # 额外依赖组
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "pre-commit>=3.0.0",
        ],
        "enhanced": [
            "colorlog>=6.7.0",
            "jsonschema>=4.17.0",
        ],
    },
)