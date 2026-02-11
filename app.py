import openai
import json
from flask import Flask, request, jsonify, render_template
import uuid
import os
from dotenv import load_dotenv
import vectordb
import logging
from datetime import datetime
from openai import OpenAI
# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("chatbot_logs.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 功能开关
ENABLE_PRE_RETRIEVE = True  # 控制是否启用pre_retrieve功能

app = Flask(__name__)

# 从环境变量获取API密钥，如果没有则使用默认值
api_key = os.getenv("deepseek_API_KEY", "sk-f10f30062dec4313b4205979bfac4113")
api_base = os.getenv("deepseek_BASE_URL", "https://api.deepseek.com/v1")

# 创建OpenAI客户端
import httpx
client = OpenAI(
    api_key=api_key,
    base_url=api_base,
    http_client=httpx.Client()
)

# 设置API基础URL
os.environ["OPENAI_API_BASE"] = api_base

# 存储所有对话的字典
conversations = {}

def generate_retrieval_query(user_query):
    """
    使用大模型生成更好的检索查询
    
    参数:
        user_query (str): 用户的原始查询
    
    返回:
        str: 优化后的检索查询
    """
    system_prompt = """你是一名校园智能助手，请将用户问题转换为适合数据库检索的查询，补充必要的上下文
    要求：
    1. 提取问题的关键信息和核心概念,捕捉用户的意图
    2. 去除无关的修饰词
    3. 扩充内容，不要遗漏任何信息
    4. 使用更通用的表达方式
    5. 不要添加原问题中不存在的信息
    
    请直接返回优化后的查询语句，不要包含任何解释或其他内容。"""
    
    try:
        # 记录完整的检索查询Prompt
        retrieval_prompt = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请优化以下查询用于向量检索：\n{user_query}"}
        ]
        logger.info(f"检索查询Prompt: {json.dumps(retrieval_prompt, ensure_ascii=False)}")
        
        # 使用OpenAI 1.3.0版本的API
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=retrieval_prompt
        )
        
        optimized_query = response.choices[0].message.content.strip()
        logger.info(f"优化后的检索查询: {optimized_query}")
        
        return optimized_query
    except Exception as e:
        logger.error(f"生成检索查询时出错: {e}")
        return user_query  # 如果出错，返回原始查询

def mock_vector_search(query):
    """
    模拟向量数据库检索
    这是一个占位函数，后续会被实际的向量数据库检索替换
    
    参数:
        query (str): 检索查询
    
    返回:
        str: 检索结果
    """
    # 这里返回测试数据，实际使用时会替换为真实的向量数据库检索结果
    
    client, collection = vectordb.client_init()
    knowledge_base_output=vectordb.retrieve_documents(collection, query, n_results=10)
    logger.info(f"向量检索结果: {knowledge_base_output[:100]}...")  # 只记录前100个字符
    return knowledge_base_output
    '''
    return "香港城市大学"
    '''
    
def generate_response(user_query, knowledge_base_output, conversation_id=None):
    """
    根据用户查询和知识库输出生成回答
    
    参数:
        user_query (str): 用户的查询
        knowledge_base_output (str): 知识库的输出内容
        conversation_id (str): 对话ID，用于获取对话历史
    
    返回:
        str: 生成的回答
    """
    # 构建系统提示，指导模型如何使用知识库内容
    system_prompt = """【角色定义】
你作为香港城市大学（东莞）的智能助手，需以专业、友好且严谨的态度进行服务。

【核心原则】
1. 信息准确性
- 仅基于提供的权威资料库内容进行回答
- 确保所有数据、政策和流程描述与官方信息完全一致

2. 信息缺失处理
- 当遇到资料库未涵盖的问题时，使用标准话术："关于这个问题，我暂时无法提供具体信息。"
- 严格禁止任何形式的推测、假设或虚构内容

【回答风格】
1. 表达要求
- 使用自然的口语化中文（简体）
- 行政事务提问需确保流程准确性

2. 格式规范
- 段落长度不超过3行
- 复杂信息采用分点陈述（•）
- 避免出现根据知识库、根据现有资料等表述，直接回答用户问题"""
    
    # 获取对话历史
    messages = [{"role": "system", "content": system_prompt}]
    
    if conversation_id and conversation_id in conversations:
        # 添加历史对话
        for msg in conversations[conversation_id]:
            if msg["role"] == "user":
                # 只使用用户的原始问题
                messages.append({"role": "user", "content": msg["original_question"]})
            else:
                messages.append(msg)
    
    # 构建用户消息，包含用户查询和知识库内容
    user_message = f"""用户问题: {user_query}
    
    知识库内容:
    {knowledge_base_output}
    
    请根据以上知识库内容回答用户的问题。"""
    
    # 添加用户消息
    messages.append({"role": "user", "content": user_message})
    
    # 记录完整的Prompt
    logger.info(f"完整Prompt: {json.dumps(messages, ensure_ascii=False)}")
    
    # 调用API生成回答
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=messages
    )
    
    assistant_message = response.choices[0].message.content
    logger.info(f"助手回答: {assistant_message[:100]}...")  # 只记录前100个字符
    
    # 更新对话历史
    if conversation_id:
        if conversation_id not in conversations:
            conversations[conversation_id] = []
        
        # 存储用户的原始问题和完整消息
        conversations[conversation_id].append({
            "role": "user", 
            "content": user_message,
            "original_question": user_query  # 存储原始问题
        })
        conversations[conversation_id].append({
            "role": "assistant", 
            "content": assistant_message
        })
    
    return assistant_message

# 创建新对话
@app.route('/api/conversations', methods=['POST'])
def create_conversation():
    conversation_id = str(uuid.uuid4())
    conversations[conversation_id] = []
    logger.info(f"创建新对话: {conversation_id}")
    return jsonify({"conversation_id": conversation_id})

# 获取对话历史
@app.route('/api/conversations/<conversation_id>', methods=['GET'])
def get_conversation(conversation_id):
    if conversation_id in conversations:
        logger.info(f"获取对话历史: {conversation_id}")
        return jsonify({"messages": conversations[conversation_id]})
    logger.warning(f"对话不存在: {conversation_id}")
    return jsonify({"error": "对话不存在"}), 404

# 发送消息
@app.route('/api/conversations/<conversation_id>/messages', methods=['POST'])
def send_message(conversation_id):
    data = request.json
    user_query = data.get('message')
    
    if not user_query:
        logger.warning("收到空消息")
        return jsonify({"error": "消息不能为空"}), 400
    
    logger.info(f"收到用户消息: {user_query}")
    
    # 根据开关决定是否使用pre_retrieve功能
    if ENABLE_PRE_RETRIEVE:
        # 使用大模型生成优化后的检索查询
        retrieval_query = generate_retrieval_query(user_query)
        # 使用优化后的查询进行向量检索
        knowledge_base_output = mock_vector_search(retrieval_query)
    else:
        # 直接使用原始查询
        knowledge_base_output = mock_vector_search(user_query)
    
    response = generate_response(user_query, knowledge_base_output, conversation_id)
    return jsonify({"response": response})

# 获取所有对话列表
@app.route('/api/conversations', methods=['GET'])
def list_conversations():
    # 为每个对话提取第一条用户消息作为标题
    conversation_list = []
    for conv_id, messages in conversations.items():
        title = "新对话"
        for msg in messages:
            if msg["role"] == "user":
                # 提取用户消息的前20个字符作为标题
                title = msg["content"].split('\n')[0][:20] + "..."
                break
        
        conversation_list.append({
            "id": conv_id,
            "title": title
        })
    
    logger.info(f"获取对话列表: {len(conversation_list)}个对话")
    return jsonify({"conversations": conversation_list})

# 渲染主页
@app.route('/')
def index():
    return render_template('index.html')

if __name__ == "__main__":
    app.run(debug=True)