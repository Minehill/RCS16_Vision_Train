# 快速开始
```cmd
python ober_new.py
```
1. 然后访问终端打印出的网址即可  
2. 网页源文件为ober_new.html

# 说明
1. 支持随机/自定义选取两种模式
2. 使用gpt-4o-mini首先总结原图的角色特征，然后微调原prompt
3. 在ober_new.py的nums_to_output参数修改需要生成的图像数量
4. 在prompt_output中，将word文档生成为提示词文本

# To Do List
1. [√] 风格数量不一致和无法点击提示词框 
2. [√] 新增倍率镜头
3. [×] 倍率镜头不适用于所有游览器。目前测试下，红米手机中的默认游览器和火狐游览器不可用，Edge游览器可用。