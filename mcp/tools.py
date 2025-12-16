"""MCP 툴 래퍼 (LangGraph/LangChain 호환)"""
import json
from typing import Dict, Any, Optional, List
from langchain_core.tools import BaseTool
from langchain_core.callbacks import CallbackManagerForToolRun
from mcp.client import MCPClient, get_mcp_client, get_available_mcp_servers
import asyncio


class MCPTool(BaseTool):
    """MCP 툴을 LangChain 툴로 래핑"""
    
    name: str
    description: str
    mcp_client: Optional[MCPClient] = None
    mcp_tool_name: str  # MCP 서버에서의 실제 툴 이름
    
    def __init__(
        self,
        name: str,
        description: str,
        mcp_tool_name: str,
        mcp_client: Optional[MCPClient] = None,
        **kwargs
    ):
        super().__init__(
            name=name,
            description=description,
            mcp_tool_name=mcp_tool_name,
            mcp_client=mcp_client,
            **kwargs
        )
    
    def _run(
        self,
        query: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """동기식 툴 실행"""
        return asyncio.run(self._arun(query, run_manager))
    
    async def _arun(
        self,
        query: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """비동기식 툴 실행"""
        client = self.mcp_client or await get_mcp_client()
        
        # 쿼리를 arguments로 변환
        arguments = {"query": query} if isinstance(query, str) else query
        
        try:
            # 클라이언트가 컨텍스트 매니저가 아닌 경우 새로 생성
            if client is None:
                client = await get_mcp_client()
            
            async with client:
                # MCP 서버 초기화 (아직 초기화되지 않은 경우)
                try:
                    await client.initialize()
                except:
                    pass  # 이미 초기화된 경우 무시
                
                # 스트리밍 결과 수집
                results = []
                async for chunk in client.call_tool(self.mcp_tool_name, arguments, stream=False):
                    results.append(chunk)
                
                # 마지막 결과 반환 또는 모든 결과 결합
                if results:
                    last_result = results[-1]
                    if isinstance(last_result, dict):
                        # MCP 표준 응답 형식 처리
                        if "content" in last_result:
                            # content는 배열일 수 있음
                            content = last_result["content"]
                            if isinstance(content, list):
                                # 텍스트 콘텐츠 추출
                                texts = []
                                for item in content:
                                    if isinstance(item, dict):
                                        if item.get("type") == "text":
                                            texts.append(item.get("text", ""))
                                        elif "text" in item:
                                            texts.append(str(item["text"]))
                                    else:
                                        texts.append(str(item))
                                return "\n".join(texts) if texts else json.dumps(last_result, ensure_ascii=False)
                            else:
                                return str(content)
                        elif "result" in last_result:
                            return str(last_result["result"])
                        elif "text" in last_result:
                            return str(last_result["text"])
                        else:
                            return json.dumps(last_result, ensure_ascii=False)
                    return str(last_result)
                return "결과가 없습니다."
        except Exception as e:
            error_msg = f"MCP 툴 실행 오류: {str(e)}"
            if run_manager:
                run_manager.on_tool_error(error_msg)
            return error_msg


def create_mcp_tool(
    name: str,
    description: str,
    mcp_tool_name: str,
    mcp_client: Optional[MCPClient] = None
) -> MCPTool:
    """MCP 툴 생성 헬퍼 함수"""
    return MCPTool(
        name=name,
        description=description,
        mcp_tool_name=mcp_tool_name,
        mcp_client=mcp_client
    )


async def get_available_mcp_tools(
    server_name: Optional[str] = None,
    mcp_client: Optional[MCPClient] = None
) -> List[MCPTool]:
    """사용 가능한 모든 MCP 툴 목록 조회 및 툴 생성"""
    if mcp_client is None:
        mcp_client = await get_mcp_client(server_name)
    
    tools = []
    
    try:
        async with mcp_client:
            # MCP 서버 초기화
            await mcp_client.initialize()
            
            # 툴 목록 조회
            tools_list = await mcp_client.list_tools()
            
            for tool_info in tools_list:
                tool_name = tool_info.get("name", "")
                tool_description = tool_info.get("description", "")
                
                if tool_name:
                    mcp_tool = create_mcp_tool(
                        name=tool_name,
                        description=tool_description,
                        mcp_tool_name=tool_name,
                        mcp_client=mcp_client
                    )
                    tools.append(mcp_tool)
    except Exception as e:
        print(f"MCP 툴 목록 조회 오류: {str(e)}")
        import traceback
        traceback.print_exc()
    
    return tools

