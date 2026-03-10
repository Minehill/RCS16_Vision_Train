# 快速开始指南

## 🚀 3步启动

### 步骤1: 安装依赖
```bash
pip install -r requirements.txt
```

或者使用快速启动脚本(自动检查并安装):
```bash
python start.py
```

### 步骤2: 启动服务器
```bash
python app.py
```

### 步骤3: 访问应用
浏览器打开:
- 手机: `https://你的局域网IP:5000`
- 电脑: `https://localhost:5000`

## 📱 使用流程

1. **允许相机权限** - 浏览器会请求相机访问权限
2. **拍摄照片** - 点击📷按钮拍照
3. **选择模型** (可选) - 从下拉菜单选择AI模型
4. **生成图片** - 点击"🎨 生成5种风格"按钮
5. **查看结果** - 左右滑动查看5张不同风格的图片
6. **下载图片** - 点击"💾 下载当前"或"📦 下载全部"

## ⚡ 特色功能

### 1️⃣ 一键生成5种风格
- 自动从42个预设提示词中随机选择5个
- 一次性生成5张不同风格的图片
- 约15-25秒完成

### 2️⃣ 实时进度显示
- 百分比进度条
- 当前处理状态文字提示
- 优雅的加载动画

### 3️⃣ 多模型支持
- gemini-2.5-flash-image (快速)
- gemini-3-pro-image-preview-4k (高质量)
- gemini-3-pro-image-preview (标准)
- gemini-3-pro-image-preview-2k (平衡)

### 4️⃣ 轮播图展示
- 左右箭头切换
- 触摸滑动支持(移动端)
- 圆点指示器
- 显示提示词名称

### 5️⃣ 批量下载
- 下载单张图片
- 一键下载全部5张
- 自动命名(含时间戳)

## 🎨 自定义提示词

### 添加新提示词
1. 在 `prompts/` 目录创建 `.txt` 文件
2. 文件名格式: `XX_描述.txt` (例如: `43_卡通风格.txt`)
3. 文件内容: 英文提示词文本
4. 重启服务器生效

### 提示词示例
```
Transform the subject into a cute cartoon character with big eyes, soft colors, and playful expression
```

## 🔧 配置说明

### API配置
修改 `app.py` 中的API密钥和地址:
```python
client = OpenAI(
    api_key="你的API密钥",
    base_url="你的API地址"
)
```

### 模型配置
修改 `app.py` 中的可用模型列表:
```python
models = [
    'model-1',
    'model-2',
    # 添加更多模型
]
```

### 生成数量配置
修改 `app.py` 中的生成数量:
```python
# 从5改为其他数字
selected_prompts = random.sample(all_prompts, 5)
```

## 📊 性能优化建议

### 提升速度
1. **并发请求**: 修改为异步API调用
2. **缓存优化**: 缓存提示词列表
3. **图片压缩**: 调整图片质量参数
4. **CDN加速**: 使用CDN分发静态资源

### 代码示例 - 并发请求
```python
import asyncio

async def process_images_parallel(prompts):
    tasks = [call_api_async(prompt) for prompt in prompts]
    return await asyncio.gather(*tasks)
```

## ❓ 常见问题

### Q1: 证书警告如何处理?
**A**: 点击"高级" → "继续访问",这是自签名证书的正常现象

### Q2: 手机无法访问?
**A**: 
- 确保手机和电脑在同一WiFi
- 检查电脑防火墙是否允许5000端口
- 尝试关闭路由器的AP隔离功能

### Q3: 生成失败?
**A**: 
- 检查API密钥是否正确
- 查看终端错误日志
- 确认网络连接正常
- 检查API配额是否用完

### Q4: 图片质量不好?
**A**: 
- 尝试切换到高质量模型(4k版本)
- 确保拍照光线充足
- 使用高分辨率的原图

### Q5: 速度太慢?
**A**: 
- 选择 flash 模型(速度更快)
- 实现并发请求(见上方优化建议)
- 减少生成数量

## 📂 项目结构

```
├── app.py                 # Flask后端服务器
├── photo_editor.html      # 前端界面
├── requirements.txt       # Python依赖
├── start.py              # 快速启动脚本
├── README.md             # 详细文档
├── QUICKSTART.md         # 本文件
├── prompts/              # 提示词库 (42个)
│   ├── 01_人物_谷物.txt
│   ├── 02_柔和_视角.txt
│   └── ...
├── ssl/                  # SSL证书
│   ├── cert.pem
│   └── key.pem
└── edited_images/        # 生成的图片 (自动创建)
```

## 🌟 最佳实践

### 拍照技巧
- ✅ 光线充足,避免阴影
- ✅ 主体清晰,焦点准确
- ✅ 背景简洁,减少干扰
- ✅ 适当构图,留有空间

### 提示词选择
- ✅ 使用预设提示词更快速
- ✅ 自定义提示词更灵活
- ✅ 英文提示词效果更好
- ✅ 描述清晰具体

### 模型选择
- **快速预览**: gemini-2.5-flash-image
- **高质量**: gemini-3-pro-image-preview-4k
- **日常使用**: gemini-3-pro-image-preview
- **平衡**: gemini-3-pro-image-preview-2k

## 💡 使用场景

### 个人娱乐
- 给宠物照片添加有趣效果
- 将自拍转换为艺术风格
- 创建个性化头像

### 内容创作
- 快速生成多种设计方案
- 探索不同艺术风格
- 制作社交媒体内容

### 学习实验
- 了解AI图像编辑
- 测试不同提示词效果
- 学习前后端开发

---

**问题反馈**: 
- 查看终端日志获取错误详情
- 检查 `edited_images/` 目录的保存结果
- 确认所有文件完整无损

**更多信息**: 查看 `README.md` 获取完整文档

**祝你使用愉快! 🎉**
