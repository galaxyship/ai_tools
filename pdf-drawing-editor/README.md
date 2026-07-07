# PDF Drawing Editor

针对 AutoCAD、开目 CAD 等工程图纸导出 PDF 的轻量本地编辑器。

当前版本：`v0.1.2`

## 功能

- 打开 PDF
- 页面预览（缩放、翻页）
- 页面旋转（90° / 180° / 270°）
- 框选区域
- 白色矩形覆盖原文字
- 输入新文字
- 导出新 PDF

## 环境要求

- Python 3.10+
- Windows / macOS / Linux

## 安装

```bash
pip install -r requirements.txt
```

## 运行

```bash
python main.py
```

## 生成 Windows 可执行版本

在 Windows 开发机上执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

生成结果：

```text
dist\PDFDrawingEditor\PDFDrawingEditor.exe
dist\PDFDrawingEditor-windows-x64.zip
```

把整个 `dist\PDFDrawingEditor` 文件夹发给普通用户，或直接分发 `dist\PDFDrawingEditor-windows-x64.zip`。用户无需安装 Python，解压后双击 `PDFDrawingEditor.exe` 即可运行。

## 使用说明

1. **文件 → 打开 PDF**：加载工程图纸 PDF。
2. 使用工具栏 **上一页 / 下一页** 切换页面，**放大 / 缩小** 调整预览。
3. **旋转 90° / 180° / 270°**：对当前页追加旋转（导出时生效）。
4. **白色覆盖**：框选要遮盖的区域，导出时会绘制白色矩形。
5. **添加文字**：框选文字区域，在对话框中输入新内容、字体与字号。
6. **文件 → 导出 PDF / 保存副本**：保存编辑后的 PDF。

## 版本说明

### v0.1.2

- 支持撤销上一步标注（编辑 → 撤销，或 `Ctrl+Z`）。
- 字体下拉列表仅显示本机已安装的字体。
- 改进预览中文字的显示位置与字号。

### v0.1.1

- 支持工程图 PDF 打开、预览、翻页、缩放、当前页旋转。
- 支持白色矩形覆盖、添加文字、导出 PDF 副本。
- 支持中文字体写入，默认使用 Windows 宋体，并可选择仿宋、黑体、微软雅黑等字体。
- 修复旋转页面后的标注坐标与文字方向问题。
- 添加 Windows 可执行版本打包脚本。
- 添加文字框自动适配：导出时如果当前字号放不下，会自动逐步缩小到 6 号；仍放不下时会提示用户增大框选区域、减少文字或降低字号。

## 已知限制

- 文字框太短或太小，仍可能无法容纳输入内容。程序会尝试自动缩小字号，但最低只会缩到 6 号；如果仍然放不下，导出时会报错提示。
- 本工具是在 PDF 上追加覆盖和新文字，不会真正修改原 PDF 里的文字对象。
- 建议导出后用浏览器、Edge 或 Acrobat 打开检查结果，再用于正式图纸流转。

## 技术栈

- Python
- [PyMuPDF](https://pymupdf.readthedocs.io/) — PDF 读写与渲染
- [PySide6](https://doc.qt.io/qtforpython/) — 桌面界面

## 页面坐标系统

所有用户标注都使用“当前页面坐标系”保存：用户在预览中看到什么方向，就按什么方向框选、覆盖和写字。

- PDF 原始 `page.rotation` 只表示源文件自带方向。
- 用户点击旋转按钮只记录新增编辑旋转。
- 预览渲染时，PyMuPDF 自动应用原始 `page.rotation`，程序只追加用户编辑旋转。
- 导出时写入最终 `page.set_rotation(原始旋转 + 编辑旋转)`。
- 白块、文字，以及以后新增的箭头/矩形，都先保存为当前页面坐标，导出时再统一转换回 PDF 内容坐标。

## v0.1.1 不包含

OCR、DWG/DXF、原 PDF 文字对象编辑、批量处理、云服务。

## 项目结构

```
pdf-drawing-editor/
├── main.py
├── requirements.txt
├── requirements-build.txt
├── build_exe.ps1
└── pdf_drawing_editor/
    ├── models.py        # 数据模型
    ├── fonts.py         # 中文字体解析
    ├── pdf_service.py   # PDF 操作
    ├── pdf_canvas.py    # 预览与框选
    └── main_window.py   # 主窗口
```
