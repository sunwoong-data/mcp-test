"""MCP 설정 로더 (mcp.json 파일 읽기)"""
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, List


class MCPServerConfig:
    """MCP 서버 설정"""
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.url: Optional[str] = config.get("url")
        self.command: Optional[str] = config.get("command")
        self.args: List[str] = config.get("args", [])
        self.headers: Dict[str, str] = config.get("headers", {})
        self.env: Dict[str, str] = config.get("env", {})
    
    def is_http(self) -> bool:
        """HTTP 기반 MCP 서버인지 확인"""
        return self.url is not None
    
    def is_stdio(self) -> bool:
        """stdio 기반 MCP 서버인지 확인"""
        return self.command is not None


def load_mcp_config(config_path: Optional[str] = None) -> Dict[str, MCPServerConfig]:
    """mcp.json 파일을 로드하여 MCP 서버 설정 반환"""
    if config_path is None:
        # 기본 경로들 시도
        possible_paths = [
            Path.home() / ".cursor" / "mcp.json",
            Path.cwd() / "mcp.json",
            Path(os.getenv("MCP_CONFIG_PATH", "")),
        ]
        
        for path in possible_paths:
            if path and path.exists():
                config_path = str(path)
                break
        
        if not config_path:
            # 환경 변수에서 직접 읽기
            mcp_servers = os.getenv("MCP_SERVERS")
            if mcp_servers:
                try:
                    config_data = json.loads(mcp_servers)
                    return _parse_config(config_data)
                except json.JSONDecodeError:
                    pass
            
            return {}
    
    if not os.path.exists(config_path):
        return {}
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        return _parse_config(config_data)
    except (json.JSONDecodeError, IOError) as e:
        print(f"MCP 설정 파일 로드 오류: {e}")
        return {}


def _parse_config(config_data: Dict[str, Any]) -> Dict[str, MCPServerConfig]:
    """설정 데이터 파싱"""
    servers = {}
    mcp_servers = config_data.get("mcpServers", {})
    
    for name, server_config in mcp_servers.items():
        if isinstance(server_config, dict):
            servers[name] = MCPServerConfig(name, server_config)
    
    return servers



