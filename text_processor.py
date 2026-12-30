# text_processor.py
import requests
import json
import os


def save_input_file(text_content, file_path="input.txt"):
    """
    将文本保存到input.txt文件
    :param text_content: 要保存的文本内容
    :param file_path: 文件路径
    :return: 成功返回True，失败返回False
    """
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(text_content)
        print(f"✅ 成功保存文本到：{file_path}，长度：{len(text_content)} 字符")
        return True
    except Exception as e:
        print(f"❌ 保存文件失败：{str(e)}")
        return False


def read_input_file(file_path="input.txt"):
    """
    读取input.txt文件中的文本内容
    :param file_path: 文件路径（默认当前目录）
    :return: 文本内容（读取失败返回None）
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            text_content = f.read().strip()

        if not text_content:
            print("⚠️  警告：input.txt文件内容为空")
            return None

        print(f"✅ 成功读取文件：{file_path}")
        print(f"📄 待处理文本长度：{len(text_content)} 字符")
        return text_content
    except FileNotFoundError:
        print(f"❌ 错误：未找到文件 {file_path}")
        return None
    except Exception as e:
        print(f"❌ 文件读取错误：{str(e)}")
        return None


def write_output_file(content, file_path="output.txt"):
    """
    将文本处理结果写入output.txt文件
    :param content: 待写入的处理结果
    :param file_path: 输出文件路径（默认当前目录）
    :return: 写入成功返回True，失败返回False
    """
    if not content:
        print("⚠️  警告：无有效内容可写入output.txt")
        return False

    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ 处理结果已保存到：{file_path}")
        return True
    except Exception as e:
        print(f"❌ 文件写入错误：{str(e)}")
        return False


def read_output_file(file_path="output.txt"):
    """
    读取output.txt文件内容
    :param file_path: 文件路径
    :return: 文件内容（读取失败返回None）
    """
    try:
        if not os.path.exists(file_path):
            return None

        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()

        return content if content else None
    except Exception as e:
        print(f"❌ 读取output.txt失败：{str(e)}")
        return None


def clear_input_output_files(input_path="input.txt", output_path="output.txt"):
    """
    清除input.txt和output.txt文件内容
    :param input_path: input.txt路径
    :param output_path: output.txt路径
    :return: None
    """
    try:
        # 清除input.txt
        if os.path.exists(input_path):
            with open(input_path, 'w', encoding='utf-8') as f:
                f.write("")
            print(f"✅ 已清除：{input_path}")

        # 清除output.txt
        if os.path.exists(output_path):
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("")
            print(f"✅ 已清除：{output_path}")

    except Exception as e:
        print(f"❌ 清除文件失败：{str(e)}")


def call_aliyun_qwen(text, api_key):
    """
    调用阿里云通义千问官方API，实现分句、关键词提取、句子总结
    :param text: 待处理文本
    :param api_key: 阿里云DashScope API-KEY
    :return: 格式化处理结果（失败返回None）
    """
    # 通义千问官方接口地址
    API_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"

    # 精心构造Prompt，确保输出格式规范
    prompt_content = f"""
    请你严格按照以下要求处理文本，仅返回处理结果，不要添加任何无关的开场白和结束语：
    任务1：分句 - 按照中文语法规则将文本分割为独立完整的句子，标注清晰的句子序号；
    任务2：关键词提取 - 提取文本的核心关键词，数量控制在5-8个，用顿号分隔；
    任务3：句子总结 - 提炼文本的核心信息，总结为2-3句通顺、完整的话，保留关键内容。

    待处理文本：
    {text}

    输出格式必须遵循：
    ### 1. 分句结果
    句子1：xxx
    句子2：xxx
    句子3：xxx
    ...

    ### 2. 关键词提取
    xxx、xxx、xxx、xxx、xxx（可扩展至8个）

    ### 3. 句子总结
    总结1：xxx
    总结2：xxx
    （若内容丰富可补充总结3：xxx）
    """

    # 请求头（携带API-KEY认证）
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # 请求参数（指定免费模型qwen-turbo，控制输出稳定性）
    request_data = {
        "model": "qwen-turbo",  # 阿里云免费轻量模型
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": prompt_content
                }
            ]
        },
        "parameters": {
            "temperature": 0.2,  # 温度越低，结果越稳定可控
            "top_p": 0.7,
            "result_format": "text",  # 返回纯文本
            "max_tokens": 1500
        }
    }

    try:
        print("\n🔍 正在调用阿里云通义千问模型...（请稍候，通常耗时1-3秒）")
        # 发送POST请求
        response = requests.post(
            url=API_URL,
            headers=headers,
            json=request_data,
            timeout=30
        )
        response.raise_for_status()

        # 解析返回结果
        response_json = response.json()
        # 优先提取核心文本内容
        raw_result = ""
        if "output" in response_json and "choices" in response_json["output"]:
            raw_result = response_json["output"]["choices"][0]["message"]["content"]
        elif "output" in response_json and "text" in response_json["output"]:
            raw_result = response_json["output"]["text"]

        # 自动清理冗余符号
        cleaned_result = raw_result.replace("####", "").lstrip("#").strip()
        return cleaned_result

    except requests.exceptions.Timeout:
        print("❌ 错误：请求超时，请检查网络连接或稍后重试")
        return None
    except requests.exceptions.HTTPError as e:
        if "401" in str(e):
            print("❌ 错误：API-KEY无效或未填写，请检查你的API-KEY是否正确")
        elif "403" in str(e):
            print("❌ 错误：API-KEY权限不足或免费额度已用尽")
        else:
            print(f"❌ HTTP请求错误：{e}")
        return None
    except Exception as e:
        print(f"❌ 模型调用未知错误：{str(e)}")
        return None


def process_text_summary(text, api_key="sk-bd69f1853e7c4979a23fdc921de7e9c8"):
    """
    处理文本总结的完整流程
    :param text: 待处理的文本
    :param api_key: 阿里云API密钥
    :return: 处理结果（成功返回文本，失败返回None）
    """
    try:
        # 1. 保存文本到input.txt
        if not save_input_file(text, "input.txt"):
            return None

        # 2. 调用API处理
        result = call_aliyun_qwen(text, api_key)

        if not result:
            return None

        # 3. 保存结果到output.txt
        if not write_output_file(result, "output.txt"):
            return None

        return result

    except Exception as e:
        print(f"❌ 文本处理流程失败：{str(e)}")
        return None