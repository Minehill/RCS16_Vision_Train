
# 后续改进计划：检测同一个社群，提供不同/各异的prompt库

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from openai import OpenAI
import base64
import os
import sys
from io import BytesIO
import logging
from datetime import datetime
import time
import random
import json  # 新增引用
from PIL import Image
import io
import re  # 用于正则提取JSON
from openai import APIError, BadRequestError, RateLimitError, APIConnectionError, Timeout

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)  # 允许跨域访问(重要!)

# 配置 OpenAI 客户端
client = OpenAI(
    api_key="sk-6TTGIXT68JOJxmKOAf5fF859C8D541C4B9Fd9466C4B79e90",
    base_url="https://api.laozhang.ai/v1"
)

# 生图模型列表
models = [
    'gemini-2.5-flash-image',
    'gemini-3-pro-image-preview-4k',
    'gemini-3-pro-image-preview',
    'gemini-3-pro-image-preview-2k',
    'gemini-3.1-flash-image-preview'
]

# 视觉辅助模型 (用于看图改 Prompt)
VISION_MODEL = 'gpt-4o-mini'

# 需要输出的图片总数
nums_to_output = 3

# 创建输出目录
OUTPUT_DIR = 'edited_images'
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)
    logger.info(f"创建输出目录: {OUTPUT_DIR}")

# 提示词文件夹
PROMPTS_DIR = 'prompts'
if not os.path.exists(PROMPTS_DIR):
    os.makedirs(PROMPTS_DIR)
    logger.info(f"创建提示词目录: {PROMPTS_DIR}")


def get_prompts_list():
    """
    返回一个提示词信息列表，列表的每个元素是一个字典
    'name': name,提示词的文件前缀
    'content': content,提示词内容
    'filename': filename，提示词的文件名
    """
    prompts = []
    try:
        if not os.path.exists(PROMPTS_DIR):
            return prompts

        for filename in os.listdir(PROMPTS_DIR):
            if filename.endswith('.txt') and filename != 'README.md':
                filepath = os.path.join(PROMPTS_DIR, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read().strip()
                        # 文件名去掉 .txt 后缀作为显示名称
                        name = filename[:-4]
                        prompts.append({
                            'name': name,
                            'content': content,
                            'filename': filename
                        })
                except Exception as e:
                    logger.error(f"读取提示词文件失败 {filename}: {e}")

        # 按名称排序
        prompts.sort(key=lambda x: x['name'])
        logger.info(f"加载了 {len(prompts)} 个预设提示词")

    except Exception as e:
        logger.error(f"获取提示词列表失败: {e}")

    return prompts


def optimize_prompts_with_vision(image_bytes, original_prompts):
    """
    核心功能：使用 Vision 模型分析图片，批量重写提示词
    :param image_bytes: 图片的二进制数据
    :param original_prompts: 包含 {'content': '...'} 的字典列表
    :return: 包含重写后 content 的列表 (如果失败则返回空列表)
    """
    try:
        start_time = time.time()
        logger.info(f"[Vision] 正在使用 {VISION_MODEL} 分析图片并优化 {len(original_prompts)} 个提示词...")

        # 1. 图片转 Base64
        base64_image = base64.b64encode(image_bytes).decode('utf-8')

        # 2. 提取纯文本提示词列表供 AI 阅读
        prompts_text_list = [p['content'] for p in original_prompts]

        # 3. 构造 System Prompt (灵魂指令)
        system_instruction = """
        你是一个专业的 Stable Diffusion 提示词优化专家。
        任务：
        1. 仔细观察上传的图片，提取人物的关键特征：性别（男/女）、发型（长/短/卷/颜色）、衣着特点、是否戴眼镜等。
        2. 我会给你一个提示词列表（JSON 数组）。
        3. 请将每个提示词中的主体描述（如 "boy", "man", "girl", "woman" 等）替换为图片中实际人物的特征描述。
        4. 重要原则：只修改人物特征，**绝对保留**提示词原有的艺术风格单词（如 "cyberpunk", "watercolor", "clay style", "neon lights" 等）。
        5. 输出格式：直接返回一个 JSON 字符串数组，包含修改后的提示词，不要包含 Markdown 标记或其他废话。
        6. 补充规则：
        1). 对于戴眼镜的描述，请你结合原提示词和画面人物是否戴眼镜作出判断，是否保留眼镜相关描述
        2). 对于性别差异，请你根据情况修改，例如当原提示词是针对男性，并且提到了“胡须”时，若原图是女性，则应该把胡须相关描述删去，或根据情况变成其他描述（例如胡须布满风霜->头发布满风霜）
        3). **注意**，如果图中有多位主体角色，可以适当修改提示词为多人版本。
        4).  **千万不要**性别反转
        示例输入 Prompts: ["A cyberpunk boy, neon, {glasses_description} are reimagined as minimalist frames", "Watercolor painting of a man"]
        示例图片特征: 长发女孩，不带眼镜
        示例输出: ["A cyberpunk girl with long hair, neon", "Watercolor painting of a girl with long hair"]
        注意，由于原图的角色没有戴眼镜，因此输出后的prompt可以把眼镜相关的内容删除
        """

        # 4. 调用 Chat API
        response = client.chat.completions.create(
            model=VISION_MODEL,
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": [
                    {"type": "text", "text": f"这是原始提示词列表: {json.dumps(prompts_text_list)}"},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}",
                            "detail": "low"  # low 模式对分析大体特征足够且更快更省钱
                        }
                    }
                ]}
            ],
            temperature=0.7,
            max_tokens=1000
        )

        content = response.choices[0].message.content.strip()

        # 5. 解析返回的 JSON
        # 有时候模型会包裹在 ```json ... ``` 中，需要清洗
        if content.startswith("```"):
            # 使用正则提取代码块中的内容
            match = re.search(r'```(?:json)?(.*?)```', content, re.DOTALL)
            if match:
                content = match.group(1).strip()

        new_prompts_list = json.loads(content)

        # 简单的校验
        if isinstance(new_prompts_list, list) and len(new_prompts_list) == len(original_prompts):
            logger.info(f"[Vision] 提示词优化成功，耗时 {time.time() - start_time:.2f}秒")
            # 打印第一个看看效果
            logger.info(f"[Vision] 示例对比: \n原: {original_prompts[0]['content']}\n新: {new_prompts_list[0]}")
            return new_prompts_list
        else:
            logger.warning(f"[Vision] 返回的列表长度不匹配或格式错误，放弃优化。")
            return None

    except Exception as e:
        logger.error(f"[Vision] 优化过程出错: {e}")
        return None

def generate_magic_prompts_with_vision(image_bytes, num_prompts):
    """
    核心新功能：AI 魔法发散模式
    完全抛弃预设库，让 AI 观察图片中的故事，自动脑补出 N 个平行宇宙或奇幻场景的 Prompt
    """
    try:
        start_time = time.time()
        logger.info(f"[Magic Vision] 正在使用 {VISION_MODEL} 分析图片故事并构思 {num_prompts} 个魔法提示词...")

        base64_image = base64.b64encode(image_bytes).decode('utf-8')

        # 核心系统指令（赋予 AI 灵魂）
        system_instruction = f"""
        你是一个顶级的 AI 图像创意总监和 Stable Diffusion 提示词专家。
        任务：
        1. 仔细观察上传的图片，精准提取人物的核心特征（性别、体型、发型、发色、面部特征、是否戴眼镜等）以及他们**正在做的事情/所处的上下文**（例如：两个女孩在玩赛车游戏、一个人在喝咖啡、一只猫在睡觉）。
        2. 基于他们“正在做的事情”，发挥极致的想象力，构思 {num_prompts} 个截然不同、令人惊叹的平行宇宙或奇幻场景，尽量保持不同prompt之间的风格各异，比如漫画风格、赛博朋克风格、写真风格等等
           - 例如：原图是“两个女孩在玩赛车游戏”。
           - 发散场景可以是：1. 她们真的坐在了赛博朋克风格的 F1 赛车里；2. 她们变成了马里奥卡丁车风格的 3D 卡通人物在彩虹赛道飙车；3. 疯狂的麦克斯废土风格的狂野飙车。
        3. 编写最终的生图 Prompt（英文为主，可夹杂必须的风格词），**必须严格保留人物的核心物理特征**，但在画风、背景、服装材质上进行天马行空的替换。
        4. 输出格式：直接返回一个合法的 JSON 数组，包含 {num_prompts} 个对象。不要有任何 Markdown 标记或额外废话。
        
        期望的 JSON 格式示例：
        [
            {{"name": "赛博朋克极速狂飙", "content": "Cyberpunk style, neon lights, two girls sitting in a futuristic flying race car, driving fast, glowing city background, highly detailed face, keeping their original facial features, short black hair and long brown hair, wearing high-tech racing suits, cinematic lighting, 8k resolution"}},
            {{"name": "废土狂野飙车", "content": "Mad Max wasteland style, post-apocalyptic... (详细描述)"}}
        ]
        """

        response = client.chat.completions.create(
            model=VISION_MODEL,
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": [
                    {"type": "text", "text": f"请观察这张图片，并为我生成 {num_prompts} 个魔法场景的 JSON 数组。"},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}",
                            "detail": "low"
                        }
                    }
                ]}
            ],
            temperature=0.85, # 稍微调高温度，让AI更有创意
            max_tokens=1500
        )

        content = response.choices[0].message.content.strip()

        # 清洗 JSON
        if content.startswith("```"):
            match = re.search(r'```(?:json)?(.*?)```', content, re.DOTALL)
            if match:
                content = match.group(1).strip()

        new_prompts_list = json.loads(content)

        if isinstance(new_prompts_list, list) and len(new_prompts_list) > 0:
            logger.info(f"[Magic Vision] 魔法提示词生成成功，耗时 {time.time() - start_time:.2f}秒")
            for idx, p in enumerate(new_prompts_list):
                # 补充标记，让后续流程知道这是自动生成的
                p['is_custom'] = True
                p['vision_optimized'] = True 
                logger.info(f"  ✨ 魔法构思 [{idx+1}] {p.get('name')}: {p.get('content')[:80]}...")
            return new_prompts_list
        else:
            logger.warning("[Magic Vision] 解析失败，返回格式不符合预期。")
            return None

    except Exception as e:
        logger.error(f"[Magic Vision] 魔法生成出错: {e}")
        return None


# 健康检查接口
@app.route('/health', methods=['GET'])
def health_check():
    """健康检查接口，用于前端检测服务器状态，并返回基础配置"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'message': '服务器运行正常',
        # === 新增配置信息 ===
        'config': {
            'nums_to_output': nums_to_output
        }
    })


# 获取提示词列表接口
@app.route('/prompts', methods=['GET'])
def get_prompts():
    """获取所有预设提示词"""
    prompts = get_prompts_list()
    return jsonify({
        'prompts': prompts,
        'count': len(prompts)
    })


# 获取模型列表接口
@app.route('/models', methods=['GET'])
def get_models():
    """获取可用模型列表"""
    return jsonify({
        'models': models,
        'count': len(models)
    })


# 提供主页
@app.route('/')
def index():
    return send_from_directory('.', 'ober_new.html')


@app.route('/edit_multi', methods=['POST'])
def edit_image_multi():
    """
    支持多种模式：
    1. mode='random': 随机选择5个不同的预设提示词
    2. mode='manual': 使用用户手动选择的提示词列表 (prompts_json)
    3. mode='specific': 使用用户提供的一个 prompt 生成5张变体
    """
    total_start_time = time.time()

    try:
        logger.info("=" * 60)
        logger.info("收到多重图片编辑请求")

        # 1. 接收基础数据
        upload_start_time = time.time()

        if 'image' not in request.files:
            return jsonify({'error': '未找到图片文件'}), 400

        image_file = request.files['image']
        model_name = request.form.get('model', models[0])
        mode = request.form.get('mode', 'random')  # 获取模式
        user_prompt = request.form.get('prompt', '')  # 指定模式下的单个提示词

        # 读取图片到内存
        image_bytes = image_file.read()
        upload_time = time.time() - upload_start_time

        logger.info(f"模式: {mode}")

        # 2. 确定要使用的提示词列表
        prompts_load_start = time.time()
        selected_prompts = []

        if mode == 'magic':
            # === 新增：AI 魔法发散模式 ===
            logger.info("进入魔法发散模式，由AI重新构思场景...")
            magic_prompts = generate_magic_prompts_with_vision(image_bytes, nums_to_output)
            if not magic_prompts:
                return jsonify({'error': 'AI 脑洞生成失败，请重试或换一张图片'}), 500
            selected_prompts = magic_prompts

        elif mode == 'manual':
            # === 自选模式 (用户手动选择多个) ===
            try:
                manual_prompts_json = request.form.get('manual_prompts', '[]')
                manual_prompts = json.loads(manual_prompts_json)

                if not manual_prompts:
                    return jsonify({'error': '自选模式下未接收到提示词数据'}), 400

                selected_prompts = manual_prompts
                logger.info(f"接收到 {len(selected_prompts)} 个用户自选提示词")

            except Exception as e:
                logger.error(f"解析自选提示词失败: {e}")
                return jsonify({'error': '提示词数据格式错误'}), 400

        elif mode == 'random':
            # === 随机模式 (随机选 N 个) ===
            all_prompts = get_prompts_list()
            if len(all_prompts) < nums_to_output:
                # 如果预设太少，就重复使用
                logger.warning(f"预设提示词少于{nums_to_output}个，将允许重复")
                while len(all_prompts) < nums_to_output and len(all_prompts) > 0:
                    all_prompts += all_prompts
                if not all_prompts:
                    return jsonify({'error': '没有找到预设提示词文件'}), 400

            # 随机选 nums_to_output 个
            if len(all_prompts) >= nums_to_output:
                selected_prompts = random.sample(all_prompts, nums_to_output)
            else:
                selected_prompts = random.choices(all_prompts, k=nums_to_output)

        else:
            # === 指定模式 (自定义/特定单选) ===
            if not user_prompt:
                return jsonify({'error': '自定义模式下提示词不能为空'}), 400

            # 创建 nums_to_output 个相同的任务
            for i in range(nums_to_output):
                selected_prompts.append({
                    'name': f'变体 {i + 1}',
                    'content': user_prompt,
                    'is_custom': True
                })

        logger.info(f"准备了 {len(selected_prompts)} 个生成任务")

        # ==========================================
        # 新增步骤：使用 Vision 模型优化提示词 (语义对齐)
        # ==========================================
        optimized_contents = optimize_prompts_with_vision(image_bytes, selected_prompts)

        if optimized_contents:
            # 如果优化成功，替换原有的 prompt content
            for i, p in enumerate(selected_prompts):
                # 记录一下旧的，方便调试
                p['original_content'] = p['content']
                p['content'] = optimized_contents[i]
                # 标记已被优化
                p['vision_optimized'] = True

                # 打印每一条的修改对比
                logger.info(f"Prompt [{i + 1}]: {p['name']}")
                logger.info(f"  🔴 原: {p['original_content'][:100]}...")  # 原文只打印前100字避免刷屏
                logger.info(f"  🟢 新: {p['content']}")
                logger.info("-" * 20)
        else:
            logger.info("使用原始提示词继续...")
        # ==========================================

        prompts_load_time = time.time() - prompts_load_start

        # 3. 循环调用 API
        results = []
        api_times = []

        # 实际循环次数由 selected_prompts 的长度决定
        total_tasks = len(selected_prompts)

        for idx, prompt_data in enumerate(selected_prompts, 1):
            if idx > 1:
                # 稍微间隔一下，避免瞬间并发过高（虽然我们是串行）
                time.sleep(1.5)

            api_start = time.time()
            prompt_text = prompt_data['content']
            prompt_name = prompt_data['name']

            logger.info(f"[{idx}/{total_tasks}] 处理: {prompt_name}")
            # 如果是优化过的，打印前几个字符示意一下
            if prompt_data.get('vision_optimized'):
                logger.info(f"       -> 优化后Prompt: {prompt_text[:50]}...")

            # 创建新的 BytesIO 对象 (因为 read 指针可能到了末尾，或者需要新的流)
            image_stream = BytesIO(image_bytes)
            image_stream.name = image_file.filename or "image.png"

            result_item = {
                'prompt_name': prompt_name,
                'prompt_text': prompt_text,
                'index': idx,
                'status': 'failed'  # 默认为失败，成功后修改
            }

            try:
                # 调用AI API
                response = client.images.edit(
                    model=model_name,
                    image=image_stream,
                    prompt=prompt_text,
                    n=1,
                    size="1024x1024"
                )

                api_time = time.time() - api_start
                api_times.append(api_time)

                # 安全检查
                if not response.data:
                    raise APIError("API返回了空数据", request=None, body=None)

                result_item['status'] = 'success'

                # 处理返回 (Base64 或 URL)
                if hasattr(response.data[0], 'b64_json') and response.data[0].b64_json:
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                    safe_name = prompt_name.replace('/', '_').replace('\\', '_').replace(':', '').strip()

                    output_filename = f'{safe_name}_{timestamp}.png'

                    output_path = os.path.join(OUTPUT_DIR, output_filename)

                    image_data = base64.b64decode(response.data[0].b64_json)
                    with open(output_path, 'wb') as f:
                        f.write(image_data)

                    result_item['image_base64'] = response.data[0].b64_json
                    result_item['saved_path'] = output_filename

                elif hasattr(response.data[0], 'url') and response.data[0].url:
                    result_item['image_url'] = response.data[0].url

            # === 详细错误捕获 ===
            except RateLimitError as e:
                err_msg = f"速率限制 (Rate Limit): {e.message}"
                logger.error(f"[{idx}] {err_msg}")
                result_item['error'] = err_msg
                result_item['error_code'] = 429
                time.sleep(2)  # 遇到限流暂停一下

            except BadRequestError as e:
                err_msg = f"请求被拒绝 (Bad Request): {e.message}"
                logger.error(f"[{idx}] {err_msg} - Code: {e.code}")
                result_item['error'] = err_msg
                result_item['error_code'] = 400

            except Exception as e:
                err_msg = f"处理错误: {str(e)}"
                logger.error(f"[{idx}] {err_msg}", exc_info=True)
                result_item['error'] = err_msg
                result_item['error_code'] = 500

            results.append(result_item)

        # 统计和返回
        total_time = time.time() - total_start_time

        return jsonify({
            'success': True,
            'results': results,
            'timing': {'total_time': round(total_time, 3)}
        })

    except Exception as e:
        logger.error(f"全局错误: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


# 保留原有的单张编辑接口
@app.route('/edit', methods=['POST'])
def edit_image():
    """原有的单张编辑接口（向后兼容）"""
    try:
        logger.info("收到单张图片编辑请求")

        if 'image' not in request.files:
            return jsonify({'error': '未找到图片文件'}), 400

        image_file = request.files['image']
        prompt = request.form.get('prompt', '')
        model_name = request.form.get('model', models[2])

        if not prompt:
            return jsonify({'error': '提示词不能为空'}), 400

        # 读取数据到内存
        image_bytes = image_file.read()
        image_stream = BytesIO(image_bytes)
        image_stream.name = image_file.filename or "image.png"

        logger.info(f"正在调用 AI API，使用模型: {model_name}")

        try:
            response = client.images.edit(
                model=model_name,
                image=image_stream,
                prompt=prompt,
                n=1,
                size="1024x1024"
            )
            logger.info("AI API 调用成功")
        except Exception as api_error:
            logger.error(f"AI API 调用失败: {str(api_error)}")
            raise Exception(f"AI 服务错误: {str(api_error)}")

        result = {}

        if hasattr(response.data[0], 'url') and response.data[0].url:
            result['image_url'] = response.data[0].url

        if hasattr(response.data[0], 'b64_json') and response.data[0].b64_json:
            result['image_base64'] = response.data[0].b64_json
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            output_filename = f'edited_{timestamp}.png'
            output_path = os.path.join(OUTPUT_DIR, output_filename)

            image_data = base64.b64decode(response.data[0].b64_json)
            with open(output_path, 'wb') as f:
                f.write(image_data)

            result['saved_path'] = output_filename

        return jsonify(result)

    except Exception as e:
        logger.error(f"处理请求时发生错误: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


# 获取编辑后的图片
@app.route('/images/<filename>')
def get_image(filename):
    """提供编辑后的图片访问"""
    try:
        return send_from_directory(OUTPUT_DIR, filename)
    except Exception as e:
        logger.error(f"获取图片失败: {str(e)}")
        return jsonify({'error': '图片不存在'}), 404


def get_local_ip():
    """获取本机局域网 IP 地址"""
    import socket
    try:
        # 创建一个 UDP 连接来获取本机 IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception:
        return "127.0.0.1"


def check_ssl_cert():
    """检查并生成 SSL 证书"""
    cert_file = 'ssl/cert.pem'
    key_file = 'ssl/key.pem'

    if os.path.exists(cert_file) and os.path.exists(key_file):
        return cert_file, key_file

    logger.warning("未找到 SSL 证书，正在生成...")

    try:
        # 尝试导入并运行证书生成
        import subprocess
        subprocess.run([sys.executable, 'generate_cert.py'], check=True)

        if os.path.exists(cert_file) and os.path.exists(key_file):
            return cert_file, key_file
    except Exception as e:
        logger.error(f"自动生成证书失败: {e}")

    return None, None


if __name__ == '__main__':
    local_ip = get_local_ip()
    port = 5000

    # 检查 SSL 证书
    cert_file, key_file = check_ssl_cert()
    use_ssl = True

    protocol = "https" if use_ssl else "http"

    print("\n" + "=" * 60)
    print("🚀 AI 图片编辑器服务器启动中...")
    print("=" * 60)

    if use_ssl:
        print(f"\n🔐 使用 HTTPS (支持手机相机访问)")
        print(f"\n📱 手机访问地址 (局域网):")
        print(f"   {protocol}://{local_ip}:{port}")
        print(f"\n💻 电脑访问地址 (本地):")
        print(f"   {protocol}://localhost:{port}")
        print(f"   {protocol}://127.0.0.1:{port}")
    else:
        print(f"\n⚠️  警告: 未启用 HTTPS，手机可能无法访问相机")
        print(f"   请运行: python generate_cert.py")
        print(f"\n📱 手机访问地址 (局域网):")
        print(f"   {protocol}://{local_ip}:{port}")
        print(f"\n💻 电脑访问地址 (本地):")
        print(f"   {protocol}://localhost:{port}")

    print(f"\n⚠️  重要提示:")
    print(f"   1. 确保手机和电脑连接到同一个 WiFi 网络")
    print(f"\n📁 编辑后的图片保存在: {os.path.abspath(OUTPUT_DIR)}")
    print(f"\n✨ 新功能:")
    print(f"   - 👁️ Vision 智能语义对齐: 已启用 (gpt-4o-mini)")
    print(f"   - 🎲 随机/自选模式: 已启用")
    print("=" * 60 + "\n")

    # 启动服务器
    if use_ssl:
        # 使用 HTTPS
        ssl_context = (cert_file, key_file)
        app.run(
            debug=True,
            host='0.0.0.0',
            port=port,
            threaded=True,
            ssl_context=ssl_context
        )
    else:
        # 使用 HTTP
        app.run(
            debug=True,
            host='0.0.0.0',
            port=port,
            threaded=True
        )