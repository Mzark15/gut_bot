from typing import Dict, List, Literal

class ConversationConfig:

    MODEL_GPT4O: str = "gpt-4o"
    MODEL_GPT4TURBO: str = "gpt-4-turbo"
    MODEL_CLAUDE: str = "claude"
    ALLOWED_MODELS: List[str] = [MODEL_GPT4O, MODEL_GPT4TURBO, MODEL_CLAUDE]

    STATUS_INITIATED: str = "initiated"
    STATUS_INPROGRESS: str = "inprogress"
    STATUS_SUCCESS: str = "success"
    STATUS_FAILED: str = "failed"

conversationConfig = ConversationConfig()