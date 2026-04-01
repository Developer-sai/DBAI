"""Auto-generate concise chat names using an LLM."""
import logging
from typing import Dict, List, Optional

logger = logging.getLogger("cogentai.autonaming")

chat_auto_namer = None


class ChatAutoNamer:
    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini"):
        try:
            from langchain_groq import ChatGroq
            self.llm = ChatGroq(api_key=api_key, model_name=model_name, temperature=0.3, max_tokens=50)
        except Exception as e:
            logger.warning(f"ChatAutoNamer init failed: {e}")
            self.llm = None

    async def generate_chat_name(self, messages: List[Dict]) -> str:
        if not messages or not self.llm:
            return "New Chat"
        try:
            # Build a short conversation summary for the prompt
            convo = "\n".join(
                f"{m.get('role','user')}: {str(m.get('content',''))[:200]}"
                for m in messages
                if m.get("role") != "system"
            )[:800]
            prompt = (
                "Based on the following conversation, generate a concise, descriptive chat name "
                "(2-5 words max). Capture the main topic. Output only the name, nothing else.\n\n"
                f"Conversation:\n{convo}\n\nChat name:"
            )
            response = await self.llm.ainvoke([{"role": "user", "content": prompt}])
            name = response.content.strip().strip('"').strip("'")
            if not name or len(name) > 60:
                return "New Chat"
            return name
        except Exception as e:
            logger.error(f"generate_chat_name error: {e}")
            return "New Chat"


def initialize_chat_auto_namer(api_key: str, model_name: str = "gpt-4o-mini"):
    global chat_auto_namer
    chat_auto_namer = ChatAutoNamer(api_key, model_name)


async def auto_generate_chat_name(messages: List[Dict]) -> str:
    if chat_auto_namer is None:
        return "New Chat"
    return await chat_auto_namer.generate_chat_name(messages)
