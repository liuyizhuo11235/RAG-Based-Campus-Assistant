# 学校智能助手

这是一个基于RAG（检索增强生成）的聊天机器人，能够根据知识库中的内容回答关于学校的问题。

## 功能特点

- 类似ChatGPT的聊天界面
- 支持多轮对话
- 对话历史记录
- 新建对话功能
- 与知识库集成

## 技术栈

- 后端：Flask, OpenAI API
- 前端：HTML, CSS, JavaScript
- 知识库：待集成

## 安装与运行

1. 克隆仓库
```
git clone <仓库地址>
cd <项目目录>
```

2. 安装依赖
```
pip install -r requirements.txt
```

3. 配置环境变量
创建`.env`文件并添加以下内容：
```
OPENAI_API_KEY=你的OpenAI API密钥
```

4. 运行应用
```
python app.py
```

5. 访问应用
打开浏览器，访问 http://localhost:5000

## 项目结构

```
.
├── app.py                 # 主应用文件
├── requirements.txt       # 项目依赖
├── static/                # 静态资源
│   ├── css/               # CSS样式
│   │   └── style.css      # 主样式文件
│   ├── js/                # JavaScript文件
│   │   └── script.js      # 主脚本文件
│   └── images/            # 图片资源
│       └── logo.png       # 学校logo
└── templates/             # HTML模板
    └── index.html         # 主页模板
```

## 知识库集成

要集成知识库，需要修改`app.py`中的`generate_response`函数，将知识库的输出传递给API。

## 贡献

欢迎提交问题和改进建议！

## 许可证

MIT 