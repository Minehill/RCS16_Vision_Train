#!/usr/bin/env python3
"""
AI图片编辑器 - 快速启动脚本
自动检查环境并启动服务
"""

import sys
import subprocess
import os

def check_python_version():
    """检查Python版本"""
    if sys.version_info < (3, 8):
        print("❌ Python版本过低,需要3.8或更高版本")
        print(f"   当前版本: {sys.version}")
        return False
    print(f"✅ Python版本: {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    return True

def check_dependencies():
    """检查依赖包"""
    required_packages = ['flask', 'flask_cors', 'openai']
    missing = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package} 已安装")
        except ImportError:
            missing.append(package)
            print(f"❌ {package} 未安装")
    
    return missing

def install_dependencies(missing):
    """安装缺失的依赖"""
    if not missing:
        return True
    
    print(f"\n📦 需要安装以下依赖: {', '.join(missing)}")
    response = input("是否自动安装? (y/n): ")
    
    if response.lower() != 'y':
        print("请手动运行: pip install -r requirements.txt")
        return False
    
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'])
        print("✅ 依赖安装完成")
        return True
    except subprocess.CalledProcessError:
        print("❌ 依赖安装失败,请手动运行: pip install -r requirements.txt")
        return False

def check_files():
    """检查必要文件"""
    required_files = ['app.py', 'photo_editor.html', 'prompts']
    missing = []
    
    for file in required_files:
        if os.path.exists(file):
            print(f"✅ {file} 存在")
        else:
            missing.append(file)
            print(f"❌ {file} 不存在")
    
    return len(missing) == 0

def main():
    print("="*60)
    print("🚀 AI图片编辑器 - 启动检查")
    print("="*60)
    print()
    
    # 检查Python版本
    if not check_python_version():
        sys.exit(1)
    print()
    
    # 检查必要文件
    print("检查必要文件...")
    if not check_files():
        print("\n❌ 缺少必要文件,请确保所有文件都已解压")
        sys.exit(1)
    print()
    
    # 检查依赖
    print("检查依赖包...")
    missing = check_dependencies()
    print()
    
    if missing:
        if not install_dependencies(missing):
            sys.exit(1)
        print()
    
    # 启动服务
    print("="*60)
    print("✨ 所有检查通过,正在启动服务器...")
    print("="*60)
    print()
    
    try:
        subprocess.run([sys.executable, 'app.py'])
    except KeyboardInterrupt:
        print("\n\n👋 服务器已停止")
    except Exception as e:
        print(f"\n❌ 启动失败: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
