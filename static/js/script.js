// 全局变量
let currentConversationId = null;

// DOM元素
const chatMessages = document.getElementById('chat-messages');
const userInput = document.getElementById('user-input');
const sendButton = document.getElementById('send-btn');
const newChatButton = document.getElementById('new-chat-btn');
const conversationList = document.getElementById('conversation-list');

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    // 加载对话列表
    loadConversations();
    
    // 创建新对话
    newChatButton.addEventListener('click', createNewConversation);
    
    // 发送消息
    sendButton.addEventListener('click', sendMessage);
    
    // 按Enter发送消息
    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    // 自动调整文本框高度
    userInput.addEventListener('input', () => {
        userInput.style.height = 'auto';
        userInput.style.height = userInput.scrollHeight + 'px';
    });
});

// 加载对话列表
async function loadConversations() {
    try {
        const response = await fetch('/api/conversations');
        const data = await response.json();
        
        conversationList.innerHTML = '';
        
        data.conversations.forEach(conv => {
            const convItem = document.createElement('div');
            convItem.className = 'conversation-item';
            if (conv.id === currentConversationId) {
                convItem.classList.add('active');
            }
            
            convItem.textContent = conv.title;
            convItem.addEventListener('click', () => loadConversation(conv.id));
            
            conversationList.appendChild(convItem);
        });
    } catch (error) {
        console.error('加载对话列表失败:', error);
    }
}

// 创建新对话
async function createNewConversation() {
    try {
        const response = await fetch('/api/conversations', {
            method: 'POST'
        });
        
        const data = await response.json();
        currentConversationId = data.conversation_id;
        
        // 清空聊天区域
        chatMessages.innerHTML = '';
        
        // 重新加载对话列表
        loadConversations();
    } catch (error) {
        console.error('创建新对话失败:', error);
    }
}

// 加载对话
async function loadConversation(conversationId) {
    try {
        const response = await fetch(`/api/conversations/${conversationId}`);
        const data = await response.json();
        
        currentConversationId = conversationId;
        
        // 清空聊天区域
        chatMessages.innerHTML = '';
        
        // 显示消息
        data.messages.forEach(msg => {
            // 确保消息格式正确
            if (msg.role === 'user') {
                // 对于用户消息，尝试提取原始问题
                const displayContent = msg.original_question || 
                    (msg.content.includes('用户问题:') ? 
                        msg.content.split('用户问题:')[1].split('知识库内容:')[0].trim() : 
                        msg.content);
                appendMessage(msg.role, displayContent, true);
            } else {
                // 对于助手消息，直接显示内容
                appendMessage(msg.role, msg.content, true);
            }
        });
        
        // 更新对话列表选中状态
        document.querySelectorAll('.conversation-item').forEach(item => {
            item.classList.remove('active');
        });
        
        // 找到并高亮当前对话
        const activeItem = Array.from(document.querySelectorAll('.conversation-item')).find(
            item => item.textContent.includes(
                data.messages[0]?.original_question || 
                (data.messages[0]?.content.includes('用户问题:') ? 
                    data.messages[0].content.split('用户问题:')[1].split('知识库内容:')[0].trim() : 
                    data.messages[0]?.content || '')
            )
        );
        
        if (activeItem) {
            activeItem.classList.add('active');
        }
    } catch (error) {
        console.error('加载对话失败:', error);
    }
}

// 发送消息
async function sendMessage() {
    const message = userInput.value.trim();
    
    if (!message) return;
    
    if (!currentConversationId) {
        await createNewConversation();
    }
    
    // 显示用户消息（只显示原始问题）
    appendMessage('user', message, false);
    
    // 清空输入框
    userInput.value = '';
    userInput.style.height = 'auto';
    
    try {
        // 发送消息到服务器
        const response = await fetch(`/api/conversations/${currentConversationId}/messages`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: message
            })
        });
        
        const data = await response.json();
        
        // 显示助手回复
        appendMessage('assistant', data.response, false);
        
        // 重新加载对话列表以更新标题
        loadConversations();
    } catch (error) {
        console.error('发送消息失败:', error);
        appendMessage('assistant', '抱歉，发生了错误，请稍后再试。', false);
    }
}

// 添加消息到聊天区域
function appendMessage(role, content, isHistory = false) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;
    
    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'user' ? 'U' : 'A';
    
    const messageContent = document.createElement('div');
    messageContent.className = 'message-content';
    
    // 处理消息内容
    let displayContent = '';
    if (role === 'user') {
        if (isHistory) {
            // 历史消息：如果有original_question就使用它，否则尝试提取用户问题
            if (typeof content === 'object' && content.original_question) {
                displayContent = content.original_question;
            } else if (typeof content === 'string' && content.includes('用户问题:')) {
                displayContent = content.split('用户问题:')[1].split('知识库内容:')[0].trim();
            } else {
                displayContent = content;
            }
        } else {
            // 新消息：直接显示用户输入
            displayContent = content;
        }
    } else {
        // 助手消息：直接显示
        displayContent = content;
    }
    
    messageContent.textContent = displayContent;
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(messageContent);
    
    chatMessages.appendChild(messageDiv);
    
    // 滚动到底部
    chatMessages.scrollTop = chatMessages.scrollHeight;
} 