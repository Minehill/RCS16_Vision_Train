import os
import re
from docx import Document


def extract_prompts_from_docx(docx_path, output_folder="output_prompts"):
    # 1. 检查文件是否存在
    if not os.path.exists(docx_path):
        print(f"错误：找不到文件 {docx_path}")
        return

    # 2. 创建输出目录
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
        print(f"已创建输出目录：{output_folder}")

    # 3. 读取 Word 文档
    doc = Document(docx_path)

    # 初始化变量
    current_filename = None
    current_content = []

    # # 正则表达式：匹配以 "数字. " 开头的行
    # # ^(\d+)  -> 捕获开头的数字
    # # \.      -> 匹配点号
    # # \s+     -> 匹配一个或多个空格
    # # (.*)    -> 捕获后面的标题内容
    # title_pattern = re.compile(r'^(\d+)\.\s+(.*)')
    # 修改后的正则表达式：
    # ^(\d+)\.\s*(.*)
    #
    # 解释：
    # ^(\d+)  -> 匹配开头的数字并捕获
    # \.      -> 匹配点号
    # \s*     -> 匹配0个或多个空格（允许无空格或任意数量空格）
    # (.*)    -> 捕获后面的标题内容

    title_pattern = re.compile(r'^(\d+)\.\s*(.*)')

    # 4. 遍历文档中的每一个段落
    for para in doc.paragraphs:
        text = para.text.strip()  # 去除首尾空格

        # 跳过空行
        if not text:
            continue

        # 检查这一行是不是标题行 (例如: "1. 星露谷像素艺术")
        match = title_pattern.match(text)

        if match:
            # === 遇到新标题时的处理 ===

            # 如果之前已经有正在处理的内容，先保存上一个文件
            if current_filename and current_content:
                save_to_txt(output_folder, current_filename, current_content)

            # 开始处理新条目
            number = match.group(1)
            title = match.group(2)

            # 构造文件名: "1_星露谷像素艺术"
            # 去除文件名中可能包含的非法字符（如 / \ : * ? " < > |）
            safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
            current_filename = f"{number}_{safe_title}"

            # 清空内容缓冲区
            current_content = []

        else:
            # === 遇到普通文本（Prompt）时的处理 ===
            # 只有当我们已经找到了一个标题后，才开始收集内容
            if current_filename is not None:
                current_content.append(text)

    # 5. 循环结束后，不要忘记保存最后一个文件
    if current_filename and current_content:
        save_to_txt(output_folder, current_filename, current_content)

    print("所有文件提取完成！")


def save_to_txt(folder, filename, content_list):
    """辅助函数：将内容列表保存为txt文件"""
    # 将多行内容合并（如果Prompt分段了的话），通常用换行符连接
    full_text = "\n".join(content_list)

    file_path = os.path.join(folder, f"{filename}.txt")

    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(full_text)
        print(f"已保存: {filename}.txt")
    except Exception as e:
        print(f"保存 {filename} 时出错: {e}")


# =================使用示例=================
if __name__ == "__main__":
    # 请将此处修改为你实际的 Word 文档路径
    word_file_path = "1.docx"

    extract_prompts_from_docx(word_file_path)