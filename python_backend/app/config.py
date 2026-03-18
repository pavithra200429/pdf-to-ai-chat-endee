import os


def get_env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value


class Settings:
    def __init__(self) -> None:
        self.endee_base_url = get_env("ENDEE_BASE_URL", "http://localhost:8080").rstrip("/")
        self.endee_auth_token = get_env("ENDEE_AUTH_TOKEN", "")

        self.endee_index_name = get_env("ENDEE_INDEX_NAME", "pdf-chat-index")
        self.endee_space_type = get_env("ENDEE_SPACE_TYPE", "cosine")
        # Original app used sentence-transformers/all-mpnet-base-v2 (768 dimensions)
        self.endee_vector_dim = int(get_env("ENDEE_VECTOR_DIM", "768"))

        self.embedding_model_name = get_env(
            "EMBEDDING_MODEL_NAME", "sentence-transformers/all-mpnet-base-v2"
        )

        self.openai_api_key = get_env("OPENAI_API_KEY", "")
        self.openai_chat_model = get_env("OPENAI_CHAT_MODEL", "gpt-4o-mini")


settings = Settings()
