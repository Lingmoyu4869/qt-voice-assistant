from PyQt5.uic import loadUi
from PyQt5.QtWidgets import QMainWindow, QApplication, QMessageBox, QFileDialog
from PyQt5.QtCore import QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QFont
import sys
import os
import threading
import numpy as np
import wave
import traceback
import time

# 导入音频处理器
try:
    from audio_processor import AudioToTextProcessor

    print("成功导入 AudioToTextProcessor")
except ImportError as e:
    print(f"导入 AudioToTextProcessor 失败: {e}")


    # 创建模拟类用于测试
    class AudioToTextProcessor:
        def __init__(self, model_size="small", use_denoise=True, detect_pauses=True):
            print(f"模拟 AudioToTextProcessor，模型大小: {model_size}")
            self.model_size = model_size
            self.use_denoise = use_denoise
            self.detect_pauses = detect_pauses
            self.is_recording = False
            self.pause_count = 0
            self.total_pause_duration = 0

        def start_recording(self):
            print("模拟开始录音")
            self.is_recording = True
            return True

        def stop_recording(self, save_path="record.wav"):
            print(f"模拟停止录音，保存到: {save_path}")
            self.is_recording = False

            # 创建模拟音频文件
            try:
                CHANNELS = 1
                RATE = 16000
                FORMAT = 2  # 16位

                # 创建1秒的静音音频
                duration = 1  # 1秒
                samples = int(RATE * duration)
                audio_data = np.zeros(samples, dtype=np.int16)

                with wave.open(save_path, 'wb') as wf:
                    wf.setnchannels(CHANNELS)
                    wf.setsampwidth(FORMAT)
                    wf.setframerate(RATE)
                    wf.writeframes(audio_data.tobytes())

                # 模拟停顿统计
                self.pause_count = 2
                self.total_pause_duration = 0.5

                print(f"创建模拟音频文件: {save_path}, 大小: {os.path.getsize(save_path)} 字节")
                return save_path
            except Exception as e:
                print(f"创建模拟文件失败: {e}")
                return ""

        def process_recorded_audio(self, audio_path, language="zh"):
            print(f"模拟处理音频: {audio_path}, 语言: {language}")
            if os.path.exists(audio_path):
                file_size = os.path.getsize(audio_path)
                print(f"音频文件存在，大小: {file_size} 字节")
                if file_size > 0:
                    # 模拟带停顿的文本（包含测试水印）
                    if self.detect_pauses and self.pause_count > 0:
                        return f"成都理工大学 工程技术学院 字幕by索兰娅 字幕by索兰娅 这是模拟的 带停顿检测 的转录文本"
                    else:
                        return "成都理工大学 工程技术学院 字幕by索兰娅 字幕by索兰娅"
                else:
                    return "错误：音频文件为空"
            else:
                return "错误：音频文件不存在"

# 导入文本处理器
try:
    from text_processor import process_text_summary, read_output_file, clear_input_output_files

    print("成功导入 text_processor")
except ImportError as e:
    print(f"导入 text_processor 失败: {e}")


    # 创建模拟函数
    def process_text_summary(text, api_key="sk-bd69f1853e7c4979a23fdc921de7e9c8"):
        print(f"模拟处理文本总结: {text[:50]}...")
        # 模拟API处理
        time.sleep(2)
        return f"""### 1. 分句结果
句子1：成都理工大学
句子2：工程技术学院
句子3：字幕by索兰娅

### 2. 关键词提取
成都理工大学、工程技术学院、字幕、索兰娅

### 3. 句子总结
总结1：这是关于成都理工大学工程技术学院的测试文本
总结2：文本中包含字幕制作信息"""


    def read_output_file(file_path="output.txt"):
        print(f"模拟读取输出文件: {file_path}")
        return None


    def clear_input_output_files(input_path="input.txt", output_path="output.txt"):
        print(f"模拟清除文件: {input_path}, {output_path}")
        try:
            # 尝试清除实际文件
            if os.path.exists(input_path):
                with open(input_path, 'w', encoding='utf-8') as f:
                    f.write("")
            if os.path.exists(output_path):
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write("")
        except:
            pass


# 信号类，用于跨线程通信
class TranscriptionSignals(QObject):
    finished = pyqtSignal(str, str)  # 音频路径，转录文本
    error = pyqtSignal(str)


class HomeWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # 先设置窗口标题
        self.setWindowTitle("智能语音助手")

        # 尝试加载UI文件，如果失败则使用动态创建
        try:
            loadUi("home.ui", self)
            print("成功加载 home.ui")
        except Exception as e:
            print(f"加载UI文件失败: {e}")
            print("使用动态UI创建")
            self.setup_ui_dynamically()

        # ========== 1. 初始化状态标签和音频处理器 ==========
        # 确保控件存在
        if not hasattr(self, 'label_record_status'):
            from PyQt5.QtWidgets import QLabel
            self.label_record_status = QLabel("录音状态", self)
            self.label_record_status.setVisible(False)

        self.is_recording = False
        self.record_file = None
        self.record_seconds = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_record_time)

        # 初始化音频处理器（启用停顿检测）
        print("初始化 AudioToTextProcessor...")
        try:
            self.audio_processor = AudioToTextProcessor(
                model_size="small",
                use_denoise=True,
                detect_pauses=True  # 启用停顿检测
            )
            print("AudioToTextProcessor 初始化成功")
        except Exception as e:
            print(f"AudioToTextProcessor 初始化失败: {e}")
            # 使用模拟处理器
            self.audio_processor = AudioToTextProcessor(detect_pauses=True)

        # 初始化信号
        self.signals = TranscriptionSignals()
        self.signals.finished.connect(self.on_transcription_finished)
        self.signals.error.connect(self.on_transcription_error)

        # ========== 2. 绑定按钮信号槽 ==========
        # 检查按钮是否存在并绑定
        buttons = [
            ('btn_stat_record', self.start_record),
            ('btn_pause_record', self.pause_record),
            ('btn_stop_record', self.stop_record),
            ('btn_import_audio', self.import_audio)
        ]

        for btn_name, slot in buttons:
            if hasattr(self, btn_name):
                btn = getattr(self, btn_name)
                if btn:
                    btn.clicked.connect(slot)
                    print(f"已绑定按钮: {btn_name}")
                else:
                    print(f"警告: 按钮 {btn_name} 为 None")
            else:
                print(f"警告: 按钮 {btn_name} 不存在")

    def setup_ui_dynamically(self):
        """动态创建UI"""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout()

        # 状态标签
        self.label_record_status = QLabel("准备录音...")
        self.label_record_status.setVisible(False)
        layout.addWidget(self.label_record_status)

        # 按钮
        self.btn_stat_record = QPushButton("开始录音")
        self.btn_pause_record = QPushButton("暂停录音")
        self.btn_stop_record = QPushButton("停止录音")
        self.btn_import_audio = QPushButton("导入音频")

        layout.addWidget(self.btn_stat_record)
        layout.addWidget(self.btn_pause_record)
        layout.addWidget(self.btn_stop_record)
        layout.addWidget(self.btn_import_audio)

        central_widget.setLayout(layout)

    def log_status(self, message):
        """记录状态信息"""
        print(message)

    def update_record_time(self):
        """每1秒更新一次录音时长和状态标签"""
        if self.is_recording:
            self.record_seconds += 1
            status_text = f"正在录音：{self.record_seconds}秒"
            self.label_record_status.setText(status_text)
            self.log_status(f"录音中... {self.record_seconds}秒")

    def start_record(self):
        """开始录音"""
        self.log_status("点击开始录音按钮")

        if self.is_recording:
            QMessageBox.warning(self, "提示", "已在录音中！")
            return

        # 重置状态
        self.is_recording = True
        self.record_seconds = 0

        # 启动音频处理器的录音
        self.log_status("启动录音设备...")

        try:
            success = self.audio_processor.start_recording()
            if not success:
                QMessageBox.warning(self, "错误", "无法启动录音设备！")
                self.is_recording = False
                return
        except Exception as e:
            self.log_status(f"启动录音失败: {e}")
            QMessageBox.warning(self, "错误", f"启动录音失败：{str(e)}")
            self.is_recording = False
            return

        # 显示状态标签并初始化文字
        self.label_record_status.setVisible(True)
        self.label_record_status.setText("正在录音：0秒")

        # 启动Qt定时器
        self.timer.start(1000)

        self.log_status("录音已开始")
        QMessageBox.information(self, "提示", "开始录音！")

    def pause_record(self):
        """暂停/恢复录音"""
        self.log_status("点击暂停/恢复录音按钮")

        if not hasattr(self, 'is_recording') or self.record_seconds == 0:
            QMessageBox.warning(self, "警告", "还未开始录音！")
            return

        if self.is_recording:
            # 暂停逻辑
            self.is_recording = False
            self.timer.stop()
            self.label_record_status.setText(f"录音已暂停：{self.record_seconds}秒")
            self.log_status("录音已暂停")
            QMessageBox.information(self, "提示", "暂停录音！")
        else:
            # 恢复逻辑
            self.is_recording = True
            self.timer.start(1000)
            self.label_record_status.setText(f"正在录音：{self.record_seconds}秒")
            self.log_status("录音已恢复")
            QMessageBox.information(self, "提示", "恢复录音！")

    def stop_record(self):
        """停止录音：停止计时 + 保存文件 + 转文字"""
        self.log_status("点击停止录音按钮")

        if not self.is_recording and self.record_seconds == 0:
            QMessageBox.warning(self, "提示", "还未开始录音！")
            return

        # 停止录音相关资源
        self.is_recording = False
        self.timer.stop()

        # 停止录音并保存文件
        self.log_status("停止录音并保存文件...")
        try:
            self.record_file = self.audio_processor.stop_recording("record.wav")

            if not self.record_file:
                self.log_status("录音文件保存失败")
                QMessageBox.warning(self, "错误", "录音文件保存失败！")
                return

            self.log_status(f"录音文件已保存: {self.record_file}")

            # 检查文件是否存在
            if os.path.exists(self.record_file):
                file_size = os.path.getsize(self.record_file)
                self.log_status(f"录音文件大小: {file_size} 字节")

                if file_size == 0:
                    self.log_status("警告：录音文件为空")
                    QMessageBox.warning(self, "警告", "录音文件为空！")
                    return
            else:
                self.log_status("错误：录音文件不存在")
                QMessageBox.warning(self, "错误", "录音文件不存在！")
                return

        except Exception as e:
            self.log_status(f"停止录音时出错: {e}")
            QMessageBox.critical(self, "错误", f"停止录音时出错：{str(e)}")
            return

        # 更新状态标签
        self.label_record_status.setText(f"录音已停止：总计{self.record_seconds}秒")

        self.log_status(f"录音已停止，总计 {self.record_seconds} 秒")
        QMessageBox.information(self, "提示", f"录音已停止！\n正在转文字处理...")

        # 在新线程中进行语音转文字处理
        processing_thread = threading.Thread(
            target=self.process_audio_transcription,
            args=(self.record_file,)
        )
        processing_thread.daemon = True
        processing_thread.start()

        self.log_status("已启动语音转文字处理线程")

    def process_audio_transcription(self, audio_file):
        """在新线程中处理语音转文字"""
        self.log_status(f"开始语音转文字处理: {audio_file}")

        try:
            # 检查文件是否存在
            if not os.path.exists(audio_file):
                error_msg = f"音频文件不存在: {audio_file}"
                self.log_status(error_msg)
                self.signals.error.emit(error_msg)
                return

            # 检查文件大小
            # 检查文件大小
            file_size = os.path.getsize(audio_file)
            self.log_status(f"音频文件大小: {file_size} 字节")

            if file_size == 0:
                error_msg = "录音文件为空！"
                self.log_status(error_msg)
                self.signals.error.emit(error_msg)
                return

            # 等待一小段时间，确保文件完全写入
            time.sleep(0.5)

            # 语音转文字
            self.log_status("开始语音转文字...")

            # 根据停顿检测设置进行处理
            text = self.audio_processor.process_recorded_audio(audio_file, language="zh")

            self.log_status(f"原始转录结果: {text}")

            if not text or text.strip() == "":
                text = "未识别到有效语音内容"
                self.log_status("警告：转录结果为空")

            # 清理水印和无关内容
            cleaned_text = self.clean_watermark_text(text)
            self.log_status(f"清理后结果: {cleaned_text}")

            # 发送完成信号
            self.signals.finished.emit(audio_file, cleaned_text)
            self.log_status("语音转文字处理完成")

        except Exception as e:
            error_detail = traceback.format_exc()
            self.log_status(f"语音转文字失败: {str(e)}")
            self.log_status(f"错误详情: {error_detail}")
            self.signals.error.emit(f"语音转文字失败：{str(e)}")

    def clean_watermark_text(self, text):
        """清理文本中的水印和不相关内容"""
        if not text:
            return text

        import re

        # 常见的水印模式
        watermark_patterns = [
            # 字幕制作人员水印
            r'字幕\s*(by|BY|By)\s*\S+娅',
            r'字幕\s*(by|BY|By)\s*\S+',
            r'(by|BY|By)\s*\S+娅',
            r'字幕\s*(by|BY|By)\s*[\u4e00-\u9fa5a-zA-Z]+',

            # 字幕组信息
            r'字幕组[:：]\s*\S+',
            r'翻译[:：]\s*\S+',
            r'时间轴[:：]\s*\S+',
            r'校对[:：]\s*\S+',
            r'压制[:：]\s*\S+',
            r'特效[:：]\s*\S+',

            # 免责声明
            r'本字幕仅供学习交流',
            r'严禁用于商业用途',
            r'请支持正版',
            r'更多精彩内容请关注',

            # 社交媒体账号
            r'微博[:：]\s*@\S+',
            r'微信公众号[:：]\s*\S+',
            r'B站[:：]\s*\S+',
            r'抖音[:：]\s*\S+',
            r'YouTube[:：]\s*\S+',

            # 其他常见水印
            r'关注.*频道',
            r'订阅.*频道',
            r'点赞.*评论',
            r'分享.*收藏',
        ]

        cleaned_text = text

        # 清理特定水印模式
        for pattern in watermark_patterns:
            cleaned_text = re.sub(pattern, '', cleaned_text, flags=re.IGNORECASE)

        # 清理多余的空格和标点
        cleaned_text = re.sub(r'\s+', ' ', cleaned_text).strip()

        # 如果清理后为空，返回原始文本
        if not cleaned_text.strip():
            return text

        return cleaned_text.strip()

    def on_transcription_finished(self, audio_file, text):
        """转录完成处理"""
        self.log_status(f"收到转录完成信号，文本长度: {len(text)}")
        print(f"转录文本内容: {text}")

        # 显示结果窗口
        self.show_result_window(audio_file, text)

    def on_transcription_error(self, error_msg):
        """转录错误处理"""
        self.log_status(f"收到转录错误信号: {error_msg}")
        QMessageBox.critical(self, "错误", error_msg)

    def show_result_window(self, audio_file, text):
        """显示结果窗口"""
        self.log_status("显示结果窗口")
        try:
            self.result_window = ResultWindow(audio_file, text)
            # 在显示前再次确认文本
            print(f"传递给ResultWindow的文本: {text[:100]}...")
            self.result_window.show()
            self.hide()
            self.log_status("成功跳转到结果窗口")
        except Exception as e:
            error_msg = f"跳转失败：{e}"
            self.log_status(error_msg)
            QMessageBox.critical(self, "错误", error_msg)

    def import_audio(self):
        """导入本地音频文件"""
        self.log_status("点击导入音频按钮")

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择音频文件",
            "",
            "音频文件 (*.wav *.mp3 *.m4a *.flac);;所有文件 (*.*)"
        )

        if file_path:
            try:
                # 检查文件是否存在
                if not os.path.exists(file_path):
                    QMessageBox.warning(self, "警告", "文件不存在！")
                    return

                self.log_status(f"导入音频文件: {file_path}")

                # 在新线程中处理导入的音频
                processing_thread = threading.Thread(
                    target=self.process_imported_audio,
                    args=(file_path,)
                )
                processing_thread.daemon = True
                processing_thread.start()

                QMessageBox.information(self, "提示", f"正在处理音频文件：{os.path.basename(file_path)}")

            except Exception as e:
                self.log_status(f"导入音频失败: {e}")
                QMessageBox.critical(self, "错误", f"导入音频失败：{e}")

    def process_imported_audio(self, file_path):
        """处理导入的音频文件"""
        self.log_status(f"开始处理导入的音频文件: {file_path}")

        try:
            # 语音转文字
            text = self.audio_processor.process_recorded_audio(file_path, language="zh")

            self.log_status(f"原始转录结果: {text}")

            # 清理水印
            cleaned_text = self.clean_watermark_text(text)
            self.log_status(f"清理后结果: {cleaned_text}")

            if not cleaned_text or cleaned_text.strip() == "":
                cleaned_text = "未识别到有效语音内容"
                self.log_status("警告：清理后转录结果为空")

            # 发送完成信号
            self.signals.finished.emit(file_path, cleaned_text)

        except Exception as e:
            error_detail = traceback.format_exc()
            self.log_status(f"导入音频转文字失败: {str(e)}")
            self.log_status(f"错误详情: {error_detail}")
            self.signals.error.emit(f"音频转文字失败：{str(e)}")


class ResultWindow(QMainWindow):
    def __init__(self, record_file=None, transcription_text=""):
        super().__init__()

        # 先设置窗口标题
        self.setWindowTitle("语音转写 & 总结结果")

        # 加载UI文件
        try:
            loadUi("Result.ui", self)
            print("成功加载 Result.ui")

            # ========== 调试：检查所有控件 ==========
            print("\n" + "=" * 60)
            print("调试：检查UI控件")
            print("=" * 60)

            # 1. 查看所有属性
            print("\n所有控件属性：")
            for attr_name in dir(self):
                try:
                    attr = getattr(self, attr_name)
                    if not attr_name.startswith('_') and not callable(attr):
                        print(f"  {attr_name}: {type(attr).__name__}")
                except:
                    pass

            # 2. 特别检查QTextEdit控件
            from PyQt5.QtWidgets import QTextEdit
            text_edits = self.findChildren(QTextEdit)
            print(f"\n找到 {len(text_edits)} 个 QTextEdit 控件：")
            for i, text_edit in enumerate(text_edits):
                print(f"  [{i}] objectName: '{text_edit.objectName()}'")
                if not hasattr(self, 'text') and text_edit.objectName() == 'text':
                    self.text = text_edit
                    print(f"    已设置为 self.text")
                if not hasattr(self, 'summary') and text_edit.objectName() == 'summary':
                    self.summary = text_edit
                    print(f"    已设置为 self.summary")

            # 3. 手动检查控件是否存在
            print(f"\n手动检查：")
            print(f"  hasattr(self, 'text'): {hasattr(self, 'text')}")
            print(f"  hasattr(self, 'summary'): {hasattr(self, 'summary')}")
            print(f"  hasattr(self, 'textEdit'): {hasattr(self, 'textEdit')}")
            print(f"  hasattr(self, 'textEdit_2'): {hasattr(self, 'textEdit_2')}")

            # 4. 检查控件的实际类型
            if hasattr(self, 'summary'):
                print(f"  self.summary 类型: {type(self.summary)}")
            if hasattr(self, 'textEdit_2'):
                print(f"  self.textEdit_2 类型: {type(self.textEdit_2)}")

            print("\n" + "=" * 60)
            # ========== 调试结束 ==========

            # 根据UI文件调整控件名称
            self.adjust_widget_names()

        except Exception as e:
            print(f"加载Result UI文件失败: {e}")
            print("使用动态UI创建结果窗口")
            self.setup_ui_dynamically()

        self.record_file = record_file
        self.transcription_text = transcription_text

        # 设置转录文本
        self.set_transcription_text(transcription_text)

        # 设置UI状态：显示"正在总结..."
        self.set_summary_text("正在生成内容总结...")

        # 在新线程中处理文本总结
        self.start_text_summary_thread(transcription_text)

        # 绑定按钮
        self.bind_buttons()

        # 设置字体和格式
        self.setup_text_format()

    def adjust_widget_names(self):
        """调整控件名称以匹配代码 - 增强版"""
        print("\n" + "=" * 60)
        print("开始调整控件名称")
        print("=" * 60)

        from PyQt5.QtWidgets import QTextEdit

        # 查找所有QTextEdit控件
        text_edits = self.findChildren(QTextEdit)
        print(f"找到 {len(text_edits)} 个 QTextEdit 控件")

        # 根据objectName分配控件
        for widget in text_edits:
            name = widget.objectName()
            print(f"  控件: objectName='{name}', widget={widget}")

            if name == "text" and not hasattr(self, 'text'):
                self.text = widget
                print(f"    ✓ 分配: self.text = 控件 '{name}'")
            elif name == "summary" and not hasattr(self, 'summary'):
                self.summary = widget
                print(f"    ✓ 分配: self.summary = 控件 '{name}'")
            elif name == "textEdit" and not hasattr(self, 'text'):
                self.text = widget
                print(f"    ✓ 分配: self.text = 控件 '{name}' (备用)")
            elif name == "textEdit_2" and not hasattr(self, 'summary'):
                self.summary = widget
                print(f"    ✓ 分配: self.summary = 控件 '{name}' (备用)")

        # 如果仍然没有找到，按顺序分配
        if len(text_edits) >= 2:
            if not hasattr(self, 'text'):
                self.text = text_edits[0]
                print(f"    ⚠ 自动分配: self.text = 第一个控件")
            if not hasattr(self, 'summary'):
                self.summary = text_edits[1]
                print(f"    ⚠ 自动分配: self.summary = 第二个控件")

        print(f"\n调整结果: text={hasattr(self, 'text')}, summary={hasattr(self, 'summary')}")
        print("=" * 60)

    def setup_ui_dynamically(self):
        """动态创建结果UI（如果UI文件加载失败）"""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QTextEdit, QHBoxLayout

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout()

        # 标题
        title_label = QLabel("语音转写 & 总结结果")
        title_font = QFont("Microsoft YaHei", 24, QFont.Bold)
        title_label.setFont(title_font)
        title_label.setStyleSheet(
            "color: #FFFFFF; background-color: rgba(255, 255, 255, 0.1); border-radius: 8px; padding: 8px 16px;")
        layout.addWidget(title_label)

        # 水平布局用于两个文本框
        text_layout = QHBoxLayout()

        # 左侧：转录文本
        text_group = QWidget()
        text_group_layout = QVBoxLayout()
        text_label = QLabel("转录文本")
        text_label.setStyleSheet("color: white; font-size: 16px; font-weight: bold;")
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setMinimumHeight(400)
        text_group_layout.addWidget(text_label)
        text_group_layout.addWidget(self.text)
        text_group.setLayout(text_group_layout)

        # 右侧：总结文本
        summary_group = QWidget()
        summary_group_layout = QVBoxLayout()
        summary_label = QLabel("内容总结")
        summary_label.setStyleSheet("color: white; font-size: 16px; font-weight: bold;")
        self.summary = QTextEdit()
        self.summary.setReadOnly(True)
        self.summary.setMinimumHeight(400)
        summary_group_layout.addWidget(summary_label)
        summary_group_layout.addWidget(self.summary)
        summary_group.setLayout(summary_group_layout)

        text_layout.addWidget(text_group)
        text_layout.addWidget(summary_group)
        layout.addLayout(text_layout)

        # 按钮布局
        button_layout = QHBoxLayout()

        self.btn_copy = QPushButton("复制转录")
        self.btn_copy_2 = QPushButton("复制总结")
        self.btn_export = QPushButton("导出总结")
        self.btn_return = QPushButton("返回首页")

        # 设置按钮样式
        button_style = """
            QPushButton {
                background-color: #000000;
                border: 2px solid #2563EB;
                border-radius: 8px;
                color: #FFFFFF;
                font-size: 16px;
                font-weight: 600;
                padding: 8px 20px;
                min-width: 150px;
                min-height: 60px;
            }
            QPushButton:hover {
                background-color: #1E40AF;
                border-color: #3B82F6;
            }
        """

        for btn in [self.btn_copy, self.btn_copy_2, self.btn_export, self.btn_return]:
            btn.setStyleSheet(button_style)
            button_layout.addWidget(btn)

        layout.addLayout(button_layout)

        central_widget.setLayout(layout)

    def start_text_summary_thread(self, text):
        """在新线程中处理文本总结"""

        def summary_task():
            try:
                print("\n" + "=" * 60)
                print("总结线程开始执行")
                print(f"传入文本长度: {len(text)}")
                print(f"文本内容: {text[:200]}...")

                # 先测试直接设置文本
                test_text = "测试：如果看到这句话，说明UI更新正常"
                print(f"\n1. 测试UI更新: {test_text}")
                self.update_summary_ui(test_text)
                time.sleep(1)  # 等待1秒看测试文本是否显示

                # 调用总结函数
                print("\n2. 开始调用 process_text_summary...")
                result = process_text_summary(text)

                if result:
                    print(f"✓ API调用成功，结果长度: {len(result)}")
                    print(f"结果预览: {result[:200]}...")

                    # 检查是否有文件输出
                    if os.path.exists("output.txt"):
                        with open("output.txt", 'r', encoding='utf-8') as f:
                            file_content = f.read()
                        print(f"output.txt 文件内容长度: {len(file_content)}")
                    else:
                        print("✗ output.txt 文件不存在")

                    # 更新UI
                    print("\n3. 准备更新UI...")
                    self.update_summary_ui(result)
                    print("✓ 已调用UI更新")
                else:
                    print("✗ API调用失败，返回None")
                    # 生成简单总结
                    simple_summary = self.generate_simple_summary(text)
                    print(f"使用简单总结: {simple_summary}")
                    self.update_summary_ui(simple_summary)

            except Exception as e:
                print(f"✗ 总结线程异常: {str(e)}")
                import traceback
                traceback.print_exc()
                self.update_summary_ui(f"总结生成失败: {str(e)[:50]}...")
            finally:
                print("总结线程结束")
                print("=" * 60 + "\n")

        # 启动线程
        print("启动总结线程...")
        summary_thread = threading.Thread(target=summary_task)
        summary_thread.daemon = True
        summary_thread.start()

    def update_summary_ui(self, summary_text):
        """在主线程中安全更新总结文本"""
        print(f"\n[update_summary_ui] 被调用，文本长度: {len(summary_text)}")

        # 确保在主线程执行
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, lambda: self.set_summary_text(summary_text))

    def generate_simple_summary(self, text):
        """生成简单总结（当API失败时使用）"""
        if not text or len(text.strip()) == 0:
            return "无有效转录内容"

        # 简化文本
        import re
        simplified = re.sub(r'\s+', ' ', text).strip()

        # 如果文本较长，取前部分作为总结
        if len(simplified) > 200:
            return f"内容总结：{simplified[:200]}..."

        return f"内容总结：{simplified}"

    def setup_text_format(self):
        """设置文本框的格式"""
        # 设置字体
        text_font = QFont("Microsoft YaHei UI", 10)

        if hasattr(self, 'text'):
            self.text.setFont(text_font)
            self.text.setStyleSheet("""
                QTextEdit {
                    background-image: url(边框.png);
                    background-repeat: no-repeat;
                    background-position: center;
                    background-size: cover;
                    padding: 30px;
                    border-radius: 8px;
                    border: 1px solid rgba(255, 255, 255, 0.2);
                    color: #333333;
                    background-color: rgba(255, 255, 255, 0.9);
                    font-family: 'Microsoft YaHei UI';
                    font-size: 12pt;
                    line-height: 1.5;
                }
            """)

        if hasattr(self, 'summary'):
            self.summary.setFont(text_font)
            self.summary.setStyleSheet("""
                QTextEdit {
                    background-image: url(边框.png);
                    background-repeat: no-repeat;
                    background-position: center;
                    background-size: cover;
                    padding: 30px;
                    border-radius: 8px;
                    border: 1px solid rgba(255, 255, 255, 0.2);
                    color: #333333;
                    background-color: rgba(255, 255, 255, 0.9);
                    font-family: 'Microsoft YaHei UI';
                    font-size: 12pt;
                    line-height: 1.5;
                }
            """)

    def set_transcription_text(self, text):
        """设置转录文本"""
        if hasattr(self, 'text'):
            # 格式化文本：添加适当的换行和缩进
            formatted_text = self.format_text_for_display(text)
            self.text.setPlainText(formatted_text)
        elif hasattr(self, 'textEdit'):
            self.textEdit.setPlainText(text)

    def set_summary_text(self, text):
        """设置总结文本 - 多个方案确保成功"""
        print(f"\n" + "=" * 60)
        print("set_summary_text 被调用")
        print(f"传入文本长度: {len(text)}")
        print(f"文本前100字符: {text[:100]}...")

        success = False

        # 方案1: 使用summary属性
        if hasattr(self, 'summary') and self.summary is not None:
            try:
                print("尝试方案1: 使用self.summary")
                self.summary.setPlainText(text)
                print("✓ 方案1成功")
                success = True
            except Exception as e:
                print(f"✗ 方案1失败: {e}")

        # 方案2: 使用textEdit_2
        if not success and hasattr(self, 'textEdit_2') and self.textEdit_2 is not None:
            try:
                print("尝试方案2: 使用self.textEdit_2")
                self.textEdit_2.setPlainText(text)
                print("✓ 方案2成功")
                success = True
            except Exception as e:
                print(f"✗ 方案2失败: {e}")

        # 方案3: 通过findChild查找
        if not success:
            try:
                print("尝试方案3: 使用findChild查找")
                from PyQt5.QtWidgets import QTextEdit
                summary_widget = self.findChild(QTextEdit, "summary")
                if summary_widget:
                    summary_widget.setPlainText(text)
                    print("✓ 方案3成功 (通过findChild查找'summary')")
                    success = True
                else:
                    print("✗ 方案3失败: 未找到名为'summary'的控件")
            except Exception as e:
                print(f"✗ 方案3失败: {e}")

        # 方案4: 查找第二个QTextEdit
        if not success:
            try:
                print("尝试方案4: 使用第二个QTextEdit")
                from PyQt5.QtWidgets import QTextEdit
                all_textedits = self.findChildren(QTextEdit)
                if len(all_textedits) >= 2:
                    all_textedits[1].setPlainText(text)
                    print("✓ 方案4成功 (使用第二个QTextEdit)")
                    success = True
                else:
                    print(f"✗ 方案4失败: 只找到{len(all_textedits)}个QTextEdit控件")
            except Exception as e:
                print(f"✗ 方案4失败: {e}")

        if success:
            print("✓ set_summary_text 成功")
        else:
            print("✗ set_summary_text 所有方案都失败了")

        # 强制刷新界面
        if success:
            try:
                QApplication.processEvents()
                print("✓ 已强制刷新界面")
            except:
                pass

        print("=" * 60)

    def format_text_for_display(self, text):
        """格式化文本以便在UI中显示"""
        if not text:
            return "无转录内容"

        # 添加适当的段落分隔
        formatted = text

        # 如果文本较长，添加换行
        if len(text) > 100:
            # 在标点符号后添加换行
            import re
            formatted = re.sub(r'([。！？])', r'\1\n', formatted)

        return formatted

    def bind_buttons(self):
        """绑定按钮事件"""
        # 复制转录文本按钮
        if hasattr(self, 'btn_copy'):
            self.btn_copy.clicked.connect(self.copy_transcript)
        elif hasattr(self, 'pushButton'):
            self.pushButton.clicked.connect(self.copy_transcript)

        # 复制总结文本按钮
        if hasattr(self, 'btn_copy_2'):
            self.btn_copy_2.clicked.connect(self.copy_summary)
        elif hasattr(self, 'pushButton_2'):
            self.pushButton_2.clicked.connect(self.copy_summary)

        # 导出按钮
        if hasattr(self, 'btn_export'):
            self.btn_export.clicked.connect(self.export_summary)
        elif hasattr(self, 'pushButton_3'):
            self.pushButton_3.clicked.connect(self.export_summary)

        # 返回按钮 - 新增清理功能
        if hasattr(self, 'btn_return'):
            self.btn_return.clicked.connect(self.back_to_home)
        elif hasattr(self, 'pushButton_4'):
            self.pushButton_4.clicked.connect(self.back_to_home)

    def copy_transcript(self):
        """复制转录文本"""
        text = ""
        if hasattr(self, 'text'):
            text = self.text.toPlainText()
        elif hasattr(self, 'textEdit'):
            text = self.textEdit.toPlainText()

        if text and text != "无转录内容":
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            QMessageBox.information(self, "提示", "转录文本已复制到剪贴板！")

    def copy_summary(self):
        """复制总结文本"""
        text = ""
        if hasattr(self, 'summary'):
            text = self.summary.toPlainText()
        elif hasattr(self, 'textEdit_2'):
            text = self.textEdit_2.toPlainText()

        if text and text != "无有效转录内容":
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            QMessageBox.information(self, "提示", "总结文本已复制到剪贴板！")

    def export_summary(self):
        """导出总结"""
        text = ""
        if hasattr(self, 'summary'):
            text = self.summary.toPlainText()
        elif hasattr(self, 'textEdit_2'):
            text = self.textEdit_2.toPlainText()

        if not text or text == "无有效转录内容":
            QMessageBox.warning(self, "警告", "总结文本为空，无法导出！")
            return

        try:
            # 让用户选择保存位置
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "导出总结",
                "总结结果.txt",
                "文本文件 (*.txt);;所有文件 (*.*)"
            )

            if file_path:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(text)
                QMessageBox.information(self, "提示", f"总结已成功导出到：\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败：{e}")

    def back_to_home(self):
        """返回主页面，并清理文件"""
        # 清理input.txt和output.txt文件
        clear_input_output_files()

        # 返回首页
        self.home_window = HomeWindow()
        self.home_window.show()
        self.hide()

    def closeEvent(self, event):
        """窗口关闭事件，清理文件"""
        clear_input_output_files()
        event.accept()


if __name__ == "__main__":
    print("启动智能语音助手...")
    app = QApplication(sys.argv)
    home = HomeWindow()
    home.show()
    print("程序已启动")
    sys.exit(app.exec_())