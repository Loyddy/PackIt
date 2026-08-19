"""Packit - a PyQt6 GUI wrapper around PyInstaller."""
from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

from PyQt6.QtCore import QProcess, Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QRadioButton, QScrollArea, QSplitter,
    QTextEdit, QVBoxLayout, QWidget,
)


class BuildProcess(QProcess):
    done = pyqtSignal(bool, int)

    def __init__(self, args, owner):
        super().__init__(owner)
        self.owner = owner
        self.failed_to_start = False
        self.setProgram(sys.executable)
        self.setArguments(["-m", "PyInstaller", *args])
        self.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.readyReadStandardOutput.connect(self.read_output)
        self.finished.connect(self.finished_process)
        self.errorOccurred.connect(self.process_error)

    def read_output(self):
        text = bytes(self.readAllStandardOutput()).decode(errors="replace")
        if text:
            self.owner.append_log(text.rstrip())

    def finished_process(self, code, status):
        if self.failed_to_start:
            return
        self.read_output()
        self.done.emit(code == 0 and status == QProcess.ExitStatus.NormalExit, code)

    def process_error(self, error):
        if error != QProcess.ProcessError.FailedToStart:
            return
        self.failed_to_start = True
        self.owner.append_log("✗ 无法启动 PyInstaller。请确认已安装 requirements.txt 中的依赖。")
        self.done.emit(False, -1)


class PackitWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Packit · Python 打包工具")
        self.resize(1080, 760)
        self.setMinimumSize(920, 650)
        self.process = None
        self.build_ui()
        self.setStyleSheet(STYLE)

    def build_ui(self):
        root = QWidget(); self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(28, 24, 28, 20); outer.setSpacing(16)
        header = QHBoxLayout()
        brand = QLabel("PACKIT"); brand.setObjectName("brand")
        heading = QVBoxLayout(); title = QLabel("Python 应用打包器"); title.setObjectName("title")
        subtitle = QLabel("用图形界面完成 PyInstaller 打包，无需打开命令行"); subtitle.setObjectName("muted")
        heading.addWidget(title); heading.addWidget(subtitle)
        header.addWidget(brand); header.addLayout(heading); header.addStretch()
        self.status = QLabel("就绪"); self.status.setObjectName("status"); header.addWidget(self.status)
        outer.addLayout(header)
        split = QSplitter(Qt.Orientation.Horizontal); split.setChildrenCollapsible(False)
        split.addWidget(self.settings_panel()); split.addWidget(self.log_panel()); split.setSizes([570, 470])
        outer.addWidget(split, 1)
        bottom = QHBoxLayout(); self.progress = QProgressBar(); self.progress.setRange(0, 0); self.progress.hide()
        bottom.addWidget(self.progress, 1); self.build_button = QPushButton("开始打包"); self.build_button.setObjectName("build")
        self.build_button.setMinimumHeight(44); self.build_button.setFixedWidth(180)
        self.build_button.clicked.connect(self.start_build); bottom.addWidget(self.build_button)
        outer.addLayout(bottom)

    def settings_panel(self):
        content = QWidget(); layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 12, 0); layout.setSpacing(13)
        box = QGroupBox("项目入口"); form = QFormLayout(box); form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.script = QLineEdit(); self.script.setPlaceholderText("选择 Python 入口文件，例如 main.py")
        form.addRow("入口文件", self.with_button(self.script, "浏览", self.choose_script))
        self.name = QLineEdit(); self.name.setPlaceholderText("默认使用入口文件名"); form.addRow("应用名称", self.name)
        self.icon = QLineEdit(); self.icon.setPlaceholderText("可选：.ico 文件")
        form.addRow("应用图标", self.with_button(self.icon, "浏览", self.choose_icon)); layout.addWidget(box)

        box = QGroupBox("打包模式"); grid = QGridLayout(box)
        self.onefile = QRadioButton("单文件（onefile）"); self.onedir = QRadioButton("文件夹（onedir）"); self.onefile.setChecked(True)
        grid.addWidget(self.onefile, 0, 0); grid.addWidget(self.onedir, 0, 1)
        self.windowed = QCheckBox("窗口应用（隐藏控制台）"); self.windowed.setChecked(True)
        self.clean = QCheckBox("清理临时构建缓存"); self.clean.setChecked(True)
        self.confirm = QCheckBox("覆盖同名输出文件"); self.confirm.setChecked(True)
        grid.addWidget(self.windowed, 1, 0); grid.addWidget(self.clean, 1, 1); grid.addWidget(self.confirm, 2, 0); layout.addWidget(box)

        box = QGroupBox("项目资源（可选）"); resources_layout = QVBoxLayout(box)
        self.resources = QListWidget(); self.resources.setMinimumHeight(125); self.resources.setAlternatingRowColors(True); resources_layout.addWidget(self.resources)
        buttons = QHBoxLayout(); add_file = QPushButton("添加文件"); add_file.clicked.connect(self.choose_resource_file)
        add_folder = QPushButton("添加文件夹"); add_folder.clicked.connect(self.choose_resource_folder); remove = QPushButton("移除选中"); remove.clicked.connect(self.remove_resource)
        buttons.addWidget(add_file); buttons.addWidget(add_folder); buttons.addStretch(); buttons.addWidget(remove); resources_layout.addLayout(buttons); layout.addWidget(box)

        box = QGroupBox("输出位置"); form = QFormLayout(box)
        self.output = QLineEdit(str(Path.cwd() / "dist")); form.addRow("输出目录", self.with_button(self.output, "浏览", self.choose_output))
        self.workpath = QLineEdit(str(Path.cwd() / "build")); form.addRow("构建缓存", self.with_button(self.workpath, "浏览", self.choose_workpath)); layout.addWidget(box); layout.addStretch()
        # The settings are taller than a small laptop window.  Scrolling the
        # complete left column prevents the resource buttons from being
        # squeezed over the list or the output section.
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll

    def log_panel(self):
        panel = QWidget(); layout = QVBoxLayout(panel); layout.setContentsMargins(12, 0, 0, 0)
        row = QHBoxLayout(); label = QLabel("构建日志"); label.setObjectName("section"); row.addWidget(label); row.addStretch()
        clear = QPushButton("清空"); clear.clicked.connect(lambda: self.log.clear()); row.addWidget(clear); layout.addLayout(row)
        self.log = QTextEdit(); self.log.setReadOnly(True); self.log.setPlaceholderText("打包输出会显示在这里…"); self.log.setFont(QFont("Cascadia Mono", 9)); layout.addWidget(self.log, 1)
        hint = QLabel("提示：请先安装 PyQt6 与 PyInstaller。输出文件会位于你选择的目录。"); hint.setObjectName("muted"); hint.setWordWrap(True); layout.addWidget(hint)
        return panel

    def with_button(self, edit, text, callback):
        row = QWidget(); box = QHBoxLayout(row); box.setContentsMargins(0, 0, 0, 0); box.addWidget(edit, 1)
        button = QPushButton(text); button.clicked.connect(callback); box.addWidget(button); return row

    def choose_script(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 Python 入口文件", "", "Python 文件 (*.py)")
        if path:
            self.script.setText(path)
            if not self.name.text().strip(): self.name.setText(Path(path).stem)

    def choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择应用图标", "", "图标文件 (*.ico)")
        if path: self.icon.setText(path)

    def choose_output(self):
        path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if path: self.output.setText(path)

    def choose_workpath(self):
        path = QFileDialog.getExistingDirectory(self, "选择构建缓存目录")
        if path: self.workpath.setText(path)

    def choose_resource_file(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "选择要打包的资源文件")
        for path in paths: self.add_resource(path)

    def choose_resource_folder(self):
        path = QFileDialog.getExistingDirectory(self, "选择要打包的资源文件夹")
        if path: self.add_resource(path)

    def add_resource(self, path):
        paths = [self.resources.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.resources.count())]
        if path not in paths:
            item = QListWidgetItem(Path(path).name + "  ·  " + path); item.setData(Qt.ItemDataRole.UserRole, path); self.resources.addItem(item)

    def resource_args(self, source, project_root):
        """Return PyInstaller data arguments with paths relative to the app root.

        A frozen application commonly loads assets beside the entry module,
        for example ``logo/logo.ico``.  Putting the selected project folder
        under ``project_name/`` would therefore make those assets invisible
        to the application.
        """
        source = source.resolve()
        project_root = project_root.resolve()
        destination = "." if source == project_root else source.name
        return ["--add-data", f"{source}{os.pathsep}{destination}"]

    def auto_resources(self, project_root):
        """Find conventional runtime resource folders next to the entry file."""
        resource_names = ("logo", "languages", "config", "assets", "resources")
        return [project_root / name for name in resource_names
                if (project_root / name).is_dir()]

    def remove_resource(self):
        for item in self.resources.selectedItems(): self.resources.takeItem(self.resources.row(item))

    def build_args(self):
        script = Path(self.script.text().strip())
        if not script.is_file() or script.suffix.lower() != ".py": raise ValueError("请选择有效的 Python 入口文件。")
        project_root = script.resolve().parent
        output = Path(self.output.text().strip() or Path.cwd() / "dist"); workpath = Path(self.workpath.text().strip() or Path.cwd() / "build")
        args = ["--noconfirm"] if self.confirm.isChecked() else []
        if self.clean.isChecked(): args.append("--clean")
        args += ["--onefile" if self.onefile.isChecked() else "--onedir", "--windowed" if self.windowed.isChecked() else "--console", "--distpath", str(output), "--workpath", str(workpath)]
        if self.name.text().strip(): args += ["--name", self.name.text().strip()]
        if self.icon.text().strip():
            if not Path(self.icon.text().strip()).is_file(): raise ValueError("应用图标文件不存在。")
            args += ["--icon", self.icon.text().strip()]
        resource_paths = []
        for i in range(self.resources.count()):
            source = Path(self.resources.item(i).data(Qt.ItemDataRole.UserRole)).resolve()
            if source.exists():
                resource_paths.append(source)

        # Automatically include the folders used by the common PyQt project
        # layout.  This fixes tray/window icons after onefile or onedir builds
        # without requiring the user to remember to add them manually.
        for source in self.auto_resources(project_root):
            # A manually selected project root already contains these folders.
            covered = any(parent == source or parent in source.parents
                          for parent in resource_paths if parent.is_dir())
            if source not in resource_paths and not covered:
                resource_paths.append(source)

        for source in resource_paths:
            if source.is_dir():
                args += self.resource_args(source, project_root)
            elif source.is_file():
                args += ["--add-data", f"{source}{os.pathsep}."]
        args.append(str(script)); return args

    def start_build(self):
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning: return
        try: args = self.build_args()
        except ValueError as error: QMessageBox.warning(self, "配置不完整", str(error)); return
        self.log.clear(); self.append_log("准备开始打包…"); self.append_log("PyInstaller " + " ".join(shlex.quote(x) for x in args))
        self.status.setText("正在打包…"); self.build_button.setEnabled(False); self.progress.show()
        self.process = BuildProcess(args, self); self.process.done.connect(self.build_finished); self.process.start()

    def append_log(self, text): self.log.append(text); self.log.ensureCursorVisible()

    def build_finished(self, success, code):
        self.progress.hide(); self.build_button.setEnabled(True); self.status.setText("打包完成" if success else "打包失败")
        if success:
            self.append_log("✓ 打包完成，输出目录：" + self.output.text().strip()); QMessageBox.information(self, "打包完成", "应用已成功生成。")
        else:
            self.append_log(f"✗ PyInstaller 退出码：{code}"); QMessageBox.critical(self, "打包失败", "打包过程中出现错误，请查看构建日志。")


STYLE = """
QMainWindow, QWidget { background: #10141c; color: #e8edf5; }
QScrollArea, QScrollArea > QWidget > QWidget { background: #10141c; border: 0; }
QLabel#brand { color: #64d8cb; font-size: 17px; font-weight: 800; letter-spacing: 2px; padding-right: 12px; }
QLabel#title { font-size: 21px; font-weight: 700; } QLabel#section { font-size: 15px; font-weight: 700; }
QLabel#muted { color: #8290a5; } QLabel#status { color: #64d8cb; background: #173a3b; border-radius: 12px; padding: 6px 13px; }
QGroupBox { border: 1px solid #273142; border-radius: 10px; margin-top: 9px; padding: 15px 12px 11px; font-weight: 700; color: #bcc8d9; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
QLineEdit, QListWidget, QTextEdit { background: #171d28; border: 1px solid #303c50; border-radius: 6px; padding: 6px 9px; color: #e8edf5; selection-background-color: #246b6a; }
QLineEdit { min-height: 28px; }
QLineEdit:focus, QListWidget:focus, QTextEdit:focus { border-color: #64d8cb; }
QPushButton { background: #202a39; border: 1px solid #344156; border-radius: 6px; padding: 7px 12px; min-height: 26px; color: #d8e1ed; }
QPushButton:hover { background: #2a394d; border-color: #64d8cb; } QPushButton#build { background: #43b9ad; color: #081719; border: 0; font-size: 14px; font-weight: 800; padding: 8px 28px; }
QPushButton#build:hover { background: #64d8cb; } QRadioButton, QCheckBox { spacing: 8px; padding: 4px; color: #cbd5e3; }
QProgressBar { border: 0; background: #202a39; border-radius: 5px; height: 8px; } QProgressBar::chunk { background: #43b9ad; border-radius: 5px; }
QSplitter::handle { background: #273142; width: 1px; }
"""


def main():
    app = QApplication(sys.argv); app.setApplicationName("Packit"); app.setStyle("Fusion")
    window = PackitWindow(); window.show(); sys.exit(app.exec())


if __name__ == "__main__": main()
