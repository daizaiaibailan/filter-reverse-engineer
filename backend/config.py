"""
配置管理 - 从环境变量 / .env 文件加载配置
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# 每次启动强制覆盖 .env 配置
load_dotenv(BASE_DIR / ".env", override=True)


class Settings:
    PROJECT_NAME = "滤镜反向工程 Skill"
    VERSION = "0.1.0"

    # OpenAI 兼容 API (DeepSeek / OpenAI / 豆包)
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")

    # 豆包4V (ByteDance Volcengine)
    DOUBAO_API_KEY: str = os.getenv("DOUBAO_API_KEY", "")
    DOUBAO_MODEL: str = os.getenv("DOUBAO_MODEL", "doubao-vision-pro-32k")

    # 多模态提供商选择: "openai" | "doubao"
    VISION_PROVIDER: str = os.getenv("VISION_PROVIDER", "openai")

    # FAISS 向量索引
    FAISS_INDEX_PATH: str = os.getenv(
        "FAISS_INDEX_PATH", str(BASE_DIR / "data" / "faiss_index")
    )
    PRESETS_META_PATH: str = os.getenv(
        "PRESETS_META_PATH", str(BASE_DIR / "data" / "presets_meta.json")
    )

    # 图片存储
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads"))

    # 服务
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # 限制
    MAX_IMAGE_SIZE_MB: int = int(os.getenv("MAX_IMAGE_SIZE_MB", "20"))
    MAX_IMAGE_SIZE_BYTES: int = MAX_IMAGE_SIZE_MB * 1024 * 1024
    MATCH_TOP_K: int = int(os.getenv("MATCH_TOP_K", "3"))


settings = Settings()
