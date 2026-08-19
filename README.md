# Packit

Packit 是一个用 PyQt6 编写的 PyInstaller 图形界面工具，所有打包选项都可以在窗口内完成。

## 启动

1. 安装 Python 3.10 或更高版本。
2. 在项目目录执行 `python -m pip install -r requirements.txt`。
3. 双击运行 `main.py`，或使用 Python 启动它。

## 功能

- 选择 Python 入口文件和应用名称
- `onefile` 单文件与 `onedir` 文件夹模式
- 窗口应用（隐藏控制台）或控制台应用
- 选择 `.ico` 图标、输出目录和构建缓存目录
- 添加需要随程序分发的文件与文件夹
- 后台执行 PyInstaller，实时查看构建日志

打包时使用的是当前 Python 环境中的 PyInstaller，因此依赖必须安装在同一个环境中。
