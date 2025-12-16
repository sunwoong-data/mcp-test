"""웹 검색 워크플로우"""
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from utils.state import SubWorkflowState
from agents.base_workflow import BaseSubWorkflow
from mcp.tools import get_available_mcp_tools, MCPTool


class WebSearchWorkflow(BaseSubWorkflow):
    """웹 검색을 수행하는 서브 워크플로우"""
    
    def __init__(self):
        super().__init__("web_search")
        self.mcp_tool: MCPTool = None
    
    async def _initialize_tool(self):
        """MCP 툴 초기화"""
        if self.mcp_tool is None:
            from mcp.client import get_available_mcp_servers
            from mcp.tools import get_available_mcp_tools
            
            # 사용 가능한 MCP 서버 확인
            servers = get_available_mcp_servers()
            if not servers:
                raise ValueError("사용 가능한 MCP 서버가 없습니다. mcp.json 파일을 확인하세요.")
            
            # 첫 번째 서버에서 툴 조회 (또는 특정 서버 지정 가능)
            server_name = servers[0]
            tools = await get_available_mcp_tools(server_name=server_name)
            
            # 웹 검색 관련 툴 찾기
            for tool in tools:
                if "search" in tool.name.lower() or "web" in tool.name.lower():
                    self.mcp_tool = tool
                    break
            
            # 툴을 찾지 못한 경우 첫 번째 툴 사용
            if self.mcp_tool is None and tools:
                self.mcp_tool = tools[0]
    
    def _build_graph(self) -> StateGraph:
        """웹 검색 워크플로우 그래프 구성"""
        workflow = StateGraph(SubWorkflowState)
        
        workflow.add_node("search", self._search_node)
        workflow.add_node("process_results", self._process_results_node)
        
        workflow.set_entry_point("search")
        workflow.add_edge("search", "process_results")
        workflow.add_edge("process_results", END)
        
        return workflow.compile()
    
    async def _search_node(self, state: SubWorkflowState) -> SubWorkflowState:
        """검색 노드 - MCP 툴을 사용하여 웹 검색 수행"""
        await self._initialize_tool()
        
        input_data = state.get("input_data", {})
        query = input_data.get("query", "")
        
        if not query:
            return {
                **state,
                "error": "검색 쿼리가 제공되지 않았습니다."
            }
        
        try:
            # MCP 툴 호출
            search_result = await self.mcp_tool._arun(query)
            
            # 툴 호출 기록
            tool_calls = state.get("mcp_tool_calls", [])
            tool_calls.append({
                "tool": self.mcp_tool.name,
                "query": query,
                "result": search_result
            })
            
            return {
                **state,
                "mcp_tool_calls": tool_calls,
                "result": {
                    "query": query,
                    "search_result": search_result,
                    "status": "success"
                }
            }
        except Exception as e:
            return {
                **state,
                "error": f"검색 중 오류 발생: {str(e)}"
            }
    
    async def _process_results_node(self, state: SubWorkflowState) -> SubWorkflowState:
        """결과 처리 노드"""
        if state.get("error"):
            return state
        
        result = state.get("result", {})
        # 결과를 정제하거나 추가 처리 수행
        processed_result = {
            **result,
            "processed": True,
            "summary": f"'{result.get('query', '')}'에 대한 검색이 완료되었습니다."
        }
        
        return {
            **state,
            "result": processed_result
        }
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """워크플로우 실행"""
        await self._initialize_tool()
        
        initial_state: SubWorkflowState = {
            "input_data": input_data,
            "mcp_tool_calls": [],
            "result": None,
            "error": None
        }
        
        result = await self.graph.ainvoke(initial_state)
        
        if result.get("error"):
            return {
                "status": "error",
                "error": result.get("error"),
                "data": None
            }
        
        return {
            "status": "success",
            "data": result.get("result", {}),
            "workflow_name": self.name
        }



