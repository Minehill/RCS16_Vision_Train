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
from PIL import Image
import io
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

models = [
    'gemini-2.5-flash-image',
    'gemini-3-pro-image-preview-4k',
    'gemini-3-pro-image-preview',
    'gemini-3-pro-image-preview-2k'
]

# 需要输出的图片总数
nums_to_output = 5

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

# 健康检查接口
@app.route('/health', methods=['GET'])
def health_check():
    """健康检查接口，用于前端检测服务器状态"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'message': '服务器运行正常'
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
    return send_from_directory('.', 'photo_editor.html')


@app.route('/edit_multi', methods=['POST'])
def edit_image_multi():
    """
    支持两种模式：
    1. mode='random': 随机选择4个不同的预设提示词
    2. mode='specific': 使用用户提供的 prompt 生成4张变体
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
        mode = request.form.get('mode', 'random')  # 获取模式，默认为随机
        user_prompt = request.form.get('prompt', '')  # 获取用户输入的提示词

        # 读取图片到内存
        image_bytes = image_file.read()
        upload_time = time.time() - upload_start_time

        logger.info(f"模式: {mode}")

        # 2. 确定要使用的提示词列表
        prompts_load_start = time.time()
        selected_prompts = []

        if mode == 'random':
            # === 随机模式 (原逻辑) ===
            all_prompts = get_prompts_list()
            if len(all_prompts) < nums_to_output:
                # 如果预设太少，就重复使用
                logger.warning(f"预设提示词少于{nums_to_output}个，将允许重复")
                # 简单扩充列表直到足够
                while len(all_prompts) < nums_to_output and len(all_prompts) > 0:
                    all_prompts += all_prompts
                if not all_prompts:
                    return jsonify({'error': '没有找到预设提示词文件'}), 400

            # 随机选nums_to_output个
            import random
            # 如果数量足够，用sample(不重复)，否则用choices(可重复)
            if len(all_prompts) >= nums_to_output:
                selected_prompts = random.sample(all_prompts, nums_to_output)
            else:
                selected_prompts = random.choices(all_prompts, k=nums_to_output)

        else:
            # === 指定模式 (自定义/特定预设) ===
            if not user_prompt:
                return jsonify({'error': '自定义模式下提示词不能为空'}), 400

            # 创建nums_to_putput个相同的任务，但因为AI生成的随机性，结果会不同
            for i in range(nums_to_output):
                selected_prompts.append({
                    'name': f'变体 {i + 1}',
                    'content': user_prompt,
                    'is_custom': True
                })

        prompts_load_time = time.time() - prompts_load_start
        logger.info(f"准备了 {len(selected_prompts)} 个生成任务")

        # 3. 循环调用 API (这部分逻辑保持不变，复用原来的代码结构)
        results = []
        api_times = []

        for idx, prompt_data in enumerate(selected_prompts, 1):
            # if idx > 1:
            #     sleep_time = 0.5  # 暂停0.5秒
            #     time.sleep(sleep_time)

            api_start = time.time()
            prompt_text = prompt_data['content']
            prompt_name = prompt_data['name']

            logger.info(f"[{idx}/{nums_to_output}] 处理: {prompt_name}")

            # 创建新的 BytesIO 对象
            image_stream = BytesIO(image_bytes)
            image_stream.name = image_file.filename or "image.png"

            # lzt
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

                # 安全检查：防止返回空数据
                if not response.data:
                    raise APIError("API返回了空数据 (可能触发了静默过滤)", request=None, body=None)

                result_item['status'] = 'success'

                # 处理返回 (Base64 或 URL)
                if hasattr(response.data[0], 'b64_json') and response.data[0].b64_json:
                    # 保存图片逻辑...
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                    output_filename = f'edited_{timestamp}_{idx}.png'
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
                # 错误码 429: 速率限制/配额不足
                err_msg = f"速率限制 (Rate Limit): {e.message}"
                logger.error(f"[{idx}] {err_msg}")
                result_item['error'] = err_msg
                result_item['error_code'] = 429
                # 建议：遇到限流时，稍微暂停一下再继续下一个
                time.sleep(2)

            except BadRequestError as e:
                # 错误码 400: 内容违规 / 图片格式错误 / 参数错误
                # 如果是内容敏感，错误信息通常包含 'safety system'
                err_msg = f"请求被拒绝 (Bad Request): {e.message}"
                logger.error(f"[{idx}] {err_msg} - Code: {e.code}")
                result_item['error'] = err_msg
                result_item['error_code'] = 400
                result_item['error_type'] = e.code  # 例如 'content_policy_violation'

            except APIConnectionError as e:
                # 网络连接问题
                err_msg = f"连接失败: {e.message}"
                logger.error(f"[{idx}] {err_msg}")
                result_item['error'] = err_msg
                result_item['error_code'] = 'Network'

            except Timeout as e:
                # 请求超时
                err_msg = f"请求超时: {e.message}"
                logger.error(f"[{idx}] {err_msg}")
                result_item['error'] = err_msg
                result_item['error_code'] = 'Timeout'

            except APIError as e:
                # 其他 API 错误 (如 500, 502)
                err_msg = f"API 服务端错误: {e.message}"
                logger.error(f"[{idx}] {err_msg}")
                result_item['error'] = err_msg
                result_item['error_code'] = e.status_code

            except Exception as e:
                # 代码本身的逻辑错误 (如文件写入失败)
                err_msg = f"系统内部错误: {str(e)}"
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
        
        if model_name not in models:
            return jsonify({'error': f'无效的模型名称: {model_name}'}), 400
        
        # 读取数据到内存
        image_bytes = image_file.read()
        logger.info(f"图片大小: {len(image_bytes) / 1024:.2f} KB")

        # 创建 BytesIO 对象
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
            logger.info(f"编辑后的图片已保存: {output_path}")
        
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
    
    print("\n" + "="*60)
    print("🚀 AI 图片编辑器服务器启动中...")
    print("="*60)
    
    if use_ssl:
        print(f"\n🔐 使用 HTTPS (支持手机相机访问)")
        print(f"\n📱 手机访问地址 (局域网):")
        print(f"   {protocol}://{local_ip}:{port}")
        print(f"\n💻 电脑访问地址 (本地):")
        print(f"   {protocol}://localhost:{port}")
        print(f"   {protocol}://127.0.0.1:{port}")
        print(f"\n⚠️  首次访问提示:")
        print(f"   由于使用自签名证书，浏览器会显示安全警告")
        print(f"   请点击「高级」→「继续访问」(Chrome)")
        print(f"   或「显示详细信息」→「访问此网站」(Safari)")
    else:
        print(f"\n⚠️  警告: 未启用 HTTPS，手机可能无法访问相机")
        print(f"   请运行: python generate_cert.py")
        print(f"\n📱 手机访问地址 (局域网):")
        print(f"   {protocol}://{local_ip}:{port}")
        print(f"\n💻 电脑访问地址 (本地):")
        print(f"   {protocol}://localhost:{port}")
    
    print(f"\n⚠️  重要提示:")
    print(f"   1. 确保手机和电脑连接到同一个 WiFi 网络")
    print(f"   2. 如果手机无法访问，请检查电脑防火墙设置")
    print(f"   3. 某些路由器可能需要关闭 AP 隔离功能")
    print(f"\n📁 编辑后的图片保存在: {os.path.abspath(OUTPUT_DIR)}")
    print(f"\n✨ 新功能:")
    print(f"   - 支持一键生成{nums_to_output}张不同风格的编辑图片")
    print(f"   - 支持手动切换AI模型")
    print(f"   - 实时显示处理进度")
    print("="*60 + "\n")
    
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
