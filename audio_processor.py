import wave
import pyaudio
import numpy as np
import whisper
import noisereduce as nr
import librosa
import soundfile as sf
from typing import Optional, Union, Tuple, List
import threading
import time


class AudioToTextProcessor:
    """
    优化后的语音转文字处理器，支持停顿检测和空格插入
    """
    # 音频基础配置
    CHUNK = 1024
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    RATE = 16000
    WAVE_OUTPUT_PATH = "record.wav"

    # 停顿检测参数
    SILENCE_THRESHOLD = 500  # 静音阈值（音量低于此值认为是静音）
    MIN_SILENCE_DURATION = 0.3  # 最短静音持续时间（秒）
    MIN_SPEECH_DURATION = 0.1  # 最短语音持续时间（秒）
    SILENCE_DB_THRESHOLD = -40  # 分贝阈值

    def __init__(self, model_size: str = "small", use_denoise: bool = True,
                 detect_pauses: bool = True):
        self.use_denoise = use_denoise
        self.detect_pauses = detect_pauses

        # 升级模型，默认使用small（精度更高）
        self.model = whisper.load_model(model_size)
        self.pa = pyaudio.PyAudio()

        # 录制状态变量
        self.is_recording = False
        self.record_frames = []
        self.recording_stream = None
        self.recording_thread = None

        # 实时停顿检测相关
        self.speech_segments = []  # 语音段列表
        self.current_segment = []  # 当前语音段
        self.in_speech = False  # 是否在语音中
        self.silence_start_time = None  # 静音开始时间

        # 统计信息
        self.pause_count = 0
        self.total_pause_duration = 0

    def _denoise_audio(self, audio_data: np.ndarray) -> np.ndarray:
        """优化后的降噪逻辑，智能提取噪声样本"""
        audio_float = audio_data.astype(np.float32) / 32768.0
        # 分块计算能量，提取低能量块作为噪声样本
        chunk_size = self.CHUNK
        num_chunks = len(audio_float) // chunk_size
        if num_chunks == 0:
            noise_clip = audio_data[:int(len(audio_data) * 0.1)]
            return nr.reduce_noise(y=audio_data, y_noise=noise_clip, sr=self.RATE, n_fft=2048, hop_length=512,
                                   prop_decrease=0.8)

        chunk_energies = []
        for i in range(num_chunks):
            chunk = audio_float[i * chunk_size: (i + 1) * chunk_size]
            energy = np.sum(np.square(chunk))
            chunk_energies.append((i, energy))

        # 取能量最低的20%作为噪声样本
        chunk_energies.sort(key=lambda x: x[1])
        low_energy_chunk_indices = [idx for idx, _ in chunk_energies[:int(num_chunks * 0.2)]]
        noise_clip = []
        for idx in low_energy_chunk_indices:
            noise_clip.append(audio_data[idx * chunk_size: (idx + 1) * chunk_size])

        noise_clip = np.concatenate(noise_clip) if noise_clip else audio_data[:int(len(audio_data) * 0.1)]
        # 降噪处理
        reduced_noise = nr.reduce_noise(
            y=audio_data,
            y_noise=noise_clip,
            sr=self.RATE,
            n_fft=2048,
            hop_length=512,
            prop_decrease=0.8
        )
        return reduced_noise

    def _preprocess_audio_format(self, audio_path: str) -> str:
        """音频格式标准化：转为16kHz单声道16位WAV"""
        try:
            y, sr = librosa.load(audio_path, sr=None)
            # 重采样
            if sr != self.RATE:
                y = librosa.resample(y, orig_sr=sr, target_sr=self.RATE)
            # 转单声道
            if len(y.shape) > 1:
                y = librosa.to_mono(y)
            # 归一化并转为16位整型
            y = y / np.max(np.abs(y)) if np.max(np.abs(y)) != 0 else y
            y_int16 = (y * 32767).astype(np.int16)
            # 保存标准化音频
            standard_audio_path = "standard_" + self.WAVE_OUTPUT_PATH
            sf.write(standard_audio_path, y_int16, self.RATE, subtype='PCM_16')
            return standard_audio_path
        except Exception as e:
            print(f"音频格式标准化失败，使用原始音频：{e}")
            return audio_path

    def _detect_pause(self, audio_chunk: np.ndarray) -> Tuple[bool, float]:
        """检测当前音频块是否为停顿"""
        # 计算音频能量
        energy = np.sum(audio_chunk.astype(np.float32) ** 2) / len(audio_chunk)

        # 转换为分贝
        if energy > 0:
            db = 10 * np.log10(energy)
        else:
            db = -100  # 极小值代表完全静音

        # 判断是否为静音
        is_silence = db < self.SILENCE_DB_THRESHOLD

        # 计算音量（用于简单阈值检测）
        amplitude = np.max(np.abs(audio_chunk))
        is_silence_simple = amplitude < self.SILENCE_THRESHOLD

        # 综合判断
        return is_silence or is_silence_simple, db

    def _audio_recording_task(self):
        """音频录制线程，带实时停顿检测"""
        self.recording_stream = self.pa.open(
            format=self.FORMAT,
            channels=self.CHANNELS,
            rate=self.RATE,
            input=True,
            frames_per_buffer=self.CHUNK
        )

        print("开始录制音频（带停顿检测）...")
        chunk_duration = self.CHUNK / self.RATE  # 每个块的时间长度

        while self.is_recording:
            try:
                data = self.recording_stream.read(self.CHUNK, exception_on_overflow=False)
                self.record_frames.append(data)

                # 如果启用了停顿检测，进行实时分析
                if self.detect_pauses:
                    audio_np = np.frombuffer(data, dtype=np.int16)
                    is_silence, db_level = self._detect_pause(audio_np)

                    if is_silence:
                        if self.in_speech:
                            # 从语音转为静音
                            if self.silence_start_time is None:
                                self.silence_start_time = time.time()
                            else:
                                # 检查静音持续时间是否达到阈值
                                silence_duration = time.time() - self.silence_start_time
                                if silence_duration >= self.MIN_SILENCE_DURATION:
                                    # 结束当前语音段
                                    if len(self.current_segment) > 0:
                                        self.speech_segments.append(self.current_segment.copy())
                                        self.current_segment = []
                                        self.in_speech = False
                                        self.pause_count += 1
                                        self.total_pause_duration += silence_duration
                                        print(f"检测到停顿 #{self.pause_count}，持续时间: {silence_duration:.2f}秒")
                    else:
                        # 检测到语音
                        self.silence_start_time = None
                        if not self.in_speech:
                            self.in_speech = True
                        # 添加到当前语音段
                        self.current_segment.append(data)

            except Exception as e:
                print(f"录音读取错误: {e}")
                break

        # 保存最后一个语音段（如果有）
        if self.detect_pauses and len(self.current_segment) > 0:
            self.speech_segments.append(self.current_segment.copy())

        # 停止录音流
        if self.recording_stream:
            self.recording_stream.stop_stream()
            self.recording_stream.close()
            self.recording_stream = None

    def start_recording(self):
        """开始录音"""
        if self.is_recording:
            print("已在录音中")
            return False

        # 重置状态
        self.is_recording = True
        self.record_frames = []
        self.speech_segments = []
        self.current_segment = []
        self.in_speech = False
        self.silence_start_time = None
        self.pause_count = 0
        self.total_pause_duration = 0

        # 启动录音线程
        self.recording_thread = threading.Thread(target=self._audio_recording_task)
        self.recording_thread.daemon = True
        self.recording_thread.start()

        print("录音已开始（带停顿检测）")
        return True

    def stop_recording(self, save_path: Optional[str] = None) -> str:
        """停止录音并保存文件"""
        if not self.is_recording:
            print("未在录音中")
            return ""

        self.is_recording = False

        # 等待录音线程结束
        if self.recording_thread:
            self.recording_thread.join(timeout=2.0)
            self.recording_thread = None

        # 停止录音流
        if self.recording_stream:
            self.recording_stream.stop_stream()
            self.recording_stream.close()
            self.recording_stream = None

        # 保存音频文件
        save_path = save_path or self.WAVE_OUTPUT_PATH

        if self.record_frames:
            try:
                wf = wave.open(save_path, 'wb')
                wf.setnchannels(self.CHANNELS)
                wf.setsampwidth(self.pa.get_sample_size(self.FORMAT))
                wf.setframerate(self.RATE)
                wf.writeframes(b''.join(self.record_frames))
                wf.close()
                print(f"音频已保存至：{save_path}")

                # 验证文件是否创建成功
                import os
                if os.path.exists(save_path):
                    file_size = os.path.getsize(save_path)
                    print(f"文件大小: {file_size} 字节")

                    # 输出停顿统计
                    if self.detect_pauses:
                        print(f"检测到 {self.pause_count} 个停顿，总停顿时间: {self.total_pause_duration:.2f}秒")
                        print(f"分割为 {len(self.speech_segments)} 个语音段")

                    if file_size > 0:
                        return save_path
                    else:
                        print("警告：保存的文件大小为0")
                        return ""
                else:
                    print("错误：文件未创建成功")
                    return ""

            except Exception as e:
                print(f"保存音频文件失败: {e}")
                return ""
        else:
            print("无录音数据")
            return ""

    def _transcribe_with_pauses(self, audio_path: str, language: str = "zh") -> str:
        """带停顿检测的语音转文字"""
        print("使用分段转录（带停顿检测）...")

        # 如果启用了停顿检测且有分割的语音段
        if self.detect_pauses and len(self.speech_segments) > 0:
            all_texts = []

            for i, segment_frames in enumerate(self.speech_segments):
                if not segment_frames:
                    continue

                # 将语音段保存为临时文件
                temp_path = f"temp_segment_{i}.wav"
                try:
                    # 保存语音段
                    wf = wave.open(temp_path, 'wb')
                    wf.setnchannels(self.CHANNELS)
                    wf.setsampwidth(self.pa.get_sample_size(self.FORMAT))
                    wf.setframerate(self.RATE)
                    wf.writeframes(b''.join(segment_frames))
                    wf.close()

                    # 转录语音段
                    segment_text = self.audio_to_text(temp_path, language)

                    if segment_text and segment_text.strip():
                        all_texts.append(segment_text.strip())
                        print(f"语音段 {i + 1}: {segment_text}")

                    # 删除临时文件
                    import os
                    if os.path.exists(temp_path):
                        os.remove(temp_path)

                except Exception as e:
                    print(f"处理语音段 {i} 失败: {e}")

            # 组合所有文本，中间用空格分隔
            if all_texts:
                combined_text = " ".join(all_texts)
                print(f"分段转录结果: {combined_text}")
                return combined_text

        # 如果没有检测到停顿或分段失败，使用完整音频转录
        print("使用完整音频转录...")
        return self.audio_to_text(audio_path, language)

    def audio_to_text(self, audio_source: Union[str, np.ndarray], language: str = "zh") -> str:
        """核心方法：优化后的语音转文字"""
        # 步骤1：音频格式标准化（仅文件路径）
        if isinstance(audio_source, str):
            audio_source = self._preprocess_audio_format(audio_source)
            wf = wave.open(audio_source, 'rb')
            n_frames = wf.getnframes()
            audio_data = np.frombuffer(wf.readframes(n_frames), dtype=np.int16)
            wf.close()
        elif isinstance(audio_source, np.ndarray):
            audio_data = audio_source
        else:
            raise ValueError("audio_source必须是WAV文件路径或numpy数组")

        # 步骤2：降噪
        if self.use_denoise:
            audio_data = self._denoise_audio(audio_data)

        # 步骤3：转为Whisper兼容格式
        audio_float = audio_data.astype(np.float32) / 32768.0

        # 步骤4：优化参数识别
        result = self.model.transcribe(
            audio_float,
            language=language,
            fp16=False,
            verbose=False,
            temperature=0.0,
            compression_ratio_threshold=1.3,
            logprob_threshold=-1.0,
            no_speech_threshold=0.6
        )

        text = result["text"].strip()

        # 步骤5：简单后处理，确保标点符号后有空格
        import re
        # 在中文标点后添加空格（如果还没有）
        text = re.sub(r'([，。！？；])', r'\1 ', text)
        # 移除多余空格
        text = re.sub(r'\s+', ' ', text).strip()

        return text

    def process_recorded_audio(self, audio_path: str, language: str = "zh") -> str:
        """处理已录制的音频文件，支持停顿检测"""
        if self.detect_pauses:
            return self._transcribe_with_pauses(audio_path, language)
        else:
            return self.audio_to_text(audio_source=audio_path, language=language)

    def process_microphone(self, record_seconds: Optional[int] = None, language: str = "zh") -> str:
        """兼容旧逻辑的固定时长录音"""
        if record_seconds is None:
            record_seconds = 5

        self.start_recording()
        import time
        time.sleep(record_seconds)
        audio_path = self.stop_recording()

        if audio_path:
            return self.process_recorded_audio(audio_path, language)
        return ""

    def __del__(self):
        """销毁时释放资源"""
        if hasattr(self, 'pa'):
            self.pa.terminate()


# ---------------------- 测试代码 ----------------------
if __name__ == "__main__":
    # 测试停顿检测功能
    print("测试停顿检测功能...")
    processor = AudioToTextProcessor(model_size="small", use_denoise=True, detect_pauses=True)

    # 录音测试
    print("开始录音（请说话并包含停顿）...")
    processor.start_recording()

    import time

    time.sleep(5)  # 录音5秒

    audio_file = processor.stop_recording("test_with_pauses.wav")

    if audio_file:
        print(f"录音保存到: {audio_file}")
        text = processor.process_recorded_audio(audio_file, language="zh")
        print(f"带停顿检测的转录结果: {text}")
    else:
        print("录音失败")