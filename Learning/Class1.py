from transformers import AutoTokenizer, AutoModel
import torch
from typing import List, Dict, Optional

class TransformerAgent:
    """基于Transformers搭建的本地Agent（核心功能：指令遵循+上下文记忆+连续交互）"""
    
    def __init__(
        self,
        name: str,
        model_name: str = "THUDM/chatglm3-6b-int4",
        instruction: str = "",
        memory_window_size: int = 10,  # 记忆窗口：最多保存10轮对话
        temperature: float = 0.6,
        max_tokens: int = 1024
    ):
        # 1. 基础配置
        self.name = name
        self.instruction = instruction  # Agent的系统指令
        self.memory_window_size = memory_window_size
        self.temperature = temperature  # 生成随机性
        self.max_tokens = max_tokens  # 最大生成长度
        
        # 2. 初始化对话记忆（格式：[{"role": "user/assistant", "content": "..."}]）
        self.memory: List[Dict[str, str]] = []
        
        # 3. 加载本地模型和分词器（首次运行自动下载模型权重，约4GB）
        print(f"正在加载模型 {model_name}...")
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True
        )
        self.model = AutoModel.from_pretrained(
            model_name,
            trust_remote_code=True,
            torch_dtype=torch.float16,
            device_map="auto"  # 自动分配到GPU/CPU
        )
        # 模型预热（加速首次推理）
        self.model = self.model.eval()
        
    def _update_memory(self, role: str, content: str):
        """更新对话记忆，超出窗口则截断（只保留最新的n轮）"""
        self.memory.append({"role": role, "content": content})
        # 截断记忆：只保留 [系统指令 + 最新n轮对话]
        if len(self.memory) > self.memory_window_size:
            self.memory = self.memory[-self.memory_window_size:]
    
    def run(self, user_input: str) -> str:
        """核心方法：接收用户输入，返回Agent回复（带上下文记忆）"""
        # 1. 将用户输入加入记忆
        self._update_memory(role="user", content=user_input)
        
        # 2. 构造对话模板（系统指令 + 记忆中的对话历史）
        messages = []
        # 添加系统指令（对应agno的instruction）
        if self.instruction:
            messages.append({"role": "system", "content": self.instruction})
        # 添加对话历史（上下文记忆）
        messages.extend(self.memory)
        
        # 3. 本地模型推理（无API调用，全程本地运行）
        try:
            response, _ = self.model.chat(
                tokenizer=self.tokenizer,
                messages=messages,
                temperature=self.temperature,
                max_new_tokens=self.max_tokens
            )
            
            # 4. 将Agent回复加入记忆
            self._update_memory(role="assistant", content=response)
            
            return response
        except Exception as e:
            error_msg = f"推理出错：{str(e)}"
            print(error_msg)
            return error_msg

# ====================== 测试运行 ======================
if __name__ == "__main__":
    # 1. 初始化Agent（配置和之前agno的Agent对齐）
    agent = TransformerAgent(
        name="Agent1",
        instruction="""你是用户搭建的第一个agent
请根据用户指令，生成对应的回复
请给予用户鼓励""",
        memory_window_size=10,
        temperature=0.6,
        max_tokens=1024
    )
    
    # 2. 单轮交互（模拟 agent.run("你好")）
    print("=== 单轮交互 ===")
    response1 = agent.run("你好")
    print(f"用户：你好")
    print(f"Agent：{response1}\n")
    
    # 3. 多轮交互（验证记忆能力）
    print("=== 多轮交互（验证上下文记忆） ===")
    response2 = agent.run("我是编程新手，学Python总觉得难")
    print(f"用户：我是编程新手，学Python总觉得难")
    print(f"Agent：{response2}\n")
    
    response3 = agent.run("你还记得我刚才说的吗？")
    print(f"用户：你还记得我刚才说的吗？")
    print(f"Agent：{response3}")