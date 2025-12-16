"""설정 관리 모듈"""
import os
from typing import Optional


class Config:
    """애플리케이션 설정"""
    
    # LLM 설정
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4")
    OPENAI_TEMPERATURE: float = float(os.getenv("OPENAI_TEMPERATURE", "0.7"))
    
    # MCP 서버 설정
    MCP_SERVER_URL: str = os.getenv("MCP_SERVER_URL", "http://localhost:8000")
    MCP_API_KEY: Optional[str] = os.getenv("MCP_API_KEY", None)
    MCP_TIMEOUT: int = int(os.getenv("MCP_TIMEOUT", "30"))
    
    # 애플리케이션 설정
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def validate(cls) -> None:
        """설정 유효성 검사"""
        if not cls.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY 환경 변수가 설정되지 않았습니다.")
        
        # MCP 설정은 mcp.json 파일에서 로드하므로 여기서는 검사하지 않음


# 전역 설정 인스턴스
config = Config()

