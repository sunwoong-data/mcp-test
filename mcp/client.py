"""MCP 클라이언트 (표준 MCP 프로토콜 지원)"""
import json
import asyncio
from typing import Dict, Any, Optional, AsyncIterator, List
import aiohttp
from mcp.config_loader import MCPServerConfig, load_mcp_config


class MCPClient:
    """MCP 서버와 통신하는 클라이언트 (JSON-RPC 2.0 기반)"""
    
    def __init__(
        self,
        server_config: MCPServerConfig,
        timeout: int = 30
    ):
        self.server_config = server_config
        self.timeout = timeout
        self.session: Optional[aiohttp.ClientSession] = None
        self._request_id = 0
    
    def _get_next_id(self) -> int:
        """다음 요청 ID 생성"""
        self._request_id += 1
        return self._request_id
    
    async def __aenter__(self):
        """비동기 컨텍스트 매니저 진입"""
        if not self.server_config.is_http():
            raise ValueError(f"MCP 서버 '{self.server_config.name}'는 HTTP 기반이 아닙니다.")
        
        headers = {
            "Content-Type": "application/json",
            **self.server_config.headers
        }
        
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        self.session = aiohttp.ClientSession(headers=headers, timeout=timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """비동기 컨텍스트 매니저 종료"""
        if self.session:
            await self.session.close()
    
    async def _send_request(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """JSON-RPC 2.0 요청 전송"""
        if not self.session:
            raise RuntimeError("MCPClient는 async context manager로 사용되어야 합니다.")
        
        request = {
            "jsonrpc": "2.0",
            "id": self._get_next_id(),
            "method": method,
        }
        
        if params:
            request["params"] = params
        
        url = self.server_config.url
        async with self.session.post(url, json=request) as response:
            response.raise_for_status()
            result = await response.json()
            
            # JSON-RPC 2.0 응답 처리
            if "error" in result:
                raise Exception(f"MCP 오류: {result['error']}")
            
            return result.get("result", {})
    
    async def initialize(self) -> Dict[str, Any]:
        """MCP 서버 초기화"""
        return await self._send_request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "langgraph-mcp-client",
                "version": "1.0.0"
            }
        })
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """사용 가능한 툴 목록 조회 (MCP 표준 메서드)"""
        result = await self._send_request("tools/list")
        
        # MCP 표준 응답 형식: { "tools": [...] }
        if isinstance(result, dict) and "tools" in result:
            return result["tools"]
        elif isinstance(result, list):
            return result
        else:
            return []
    
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        stream: bool = False
    ) -> AsyncIterator[Dict[str, Any]]:
        """MCP 툴 호출 (MCP 표준 메서드)"""
        if stream:
            # 스트리밍 요청
            async for chunk in self._call_tool_stream(tool_name, arguments):
                yield chunk
        else:
            # 일반 요청
            result = await self._send_request("tools/call", {
                "name": tool_name,
                "arguments": arguments or {}
            })
            yield result
    
    async def _call_tool_stream(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> AsyncIterator[Dict[str, Any]]:
        """스트리밍 툴 호출"""
        if not self.session:
            raise RuntimeError("MCPClient는 async context manager로 사용되어야 합니다.")
        
        request = {
            "jsonrpc": "2.0",
            "id": self._get_next_id(),
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments or {}
            }
        }
        
        url = self.server_config.url
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            **self.server_config.headers
        }
        
        async with self.session.post(url, json=request, headers=headers) as response:
            response.raise_for_status()
            
            # SSE 스트림 처리
            buffer = ""
            async for chunk in response.content.iter_any():
                if chunk:
                    buffer += chunk.decode('utf-8', errors='ignore')
                    lines = buffer.split('\n')
                    buffer = lines[-1]  # 마지막 불완전한 라인 보관
                    
                    for line in lines[:-1]:
                        line = line.strip()
                        if line.startswith('data: '):
                            data_str = line[6:]  # 'data: ' 제거
                            if data_str:
                                try:
                                    data = json.loads(data_str)
                                    # JSON-RPC 2.0 스트리밍 응답 처리
                                    if "result" in data:
                                        yield data["result"]
                                    elif "params" in data:  # notification
                                        yield data["params"]
                                    else:
                                        yield data
                                except json.JSONDecodeError:
                                    continue
    
    async def call_tool_sync(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """MCP 툴 호출 (동기식, 스트리밍 없음)"""
        result = None
        async for chunk in self.call_tool(tool_name, arguments, stream=False):
            result = chunk
        return result or {}


# 전역 MCP 클라이언트 관리
_mcp_clients: Dict[str, MCPClient] = {}


async def get_mcp_client(server_name: Optional[str] = None) -> MCPClient:
    """MCP 클라이언트 인스턴스 생성 또는 반환"""
    configs = load_mcp_config()
    
    if not configs:
        raise ValueError("MCP 설정을 찾을 수 없습니다. mcp.json 파일을 확인하세요.")
    
    # 서버 이름이 지정되지 않은 경우 첫 번째 서버 사용
    if server_name is None:
        server_name = list(configs.keys())[0]
    
    if server_name not in configs:
        raise ValueError(f"MCP 서버 '{server_name}'를 찾을 수 없습니다. 사용 가능한 서버: {list(configs.keys())}")
    
    server_config = configs[server_name]
    
    # HTTP 기반 서버만 지원 (stdio는 추후 구현 가능)
    if not server_config.is_http():
        raise ValueError(f"MCP 서버 '{server_name}'는 HTTP 기반이 아닙니다. 현재는 HTTP 기반 서버만 지원됩니다.")
    
    # 클라이언트 캐싱
    if server_name not in _mcp_clients:
        _mcp_clients[server_name] = MCPClient(server_config)
    
    return _mcp_clients[server_name]


def get_available_mcp_servers() -> List[str]:
    """사용 가능한 MCP 서버 목록 반환"""
    configs = load_mcp_config()
    return list(configs.keys())
