"""서브 워크플로우 베이스 클래스"""
from abc import ABC, abstractmethod
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from utils.state import SubWorkflowState


class BaseSubWorkflow(ABC):
    """서브 워크플로우 베이스 클래스"""
    
    def __init__(self, name: str):
        self.name = name
        self.graph = self._build_graph()
    
    @abstractmethod
    def _build_graph(self) -> StateGraph:
        """워크플로우 그래프 구성"""
        pass
    
    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """워크플로우 실행"""
        pass
    
    def get_graph(self) -> StateGraph:
        """워크플로우 그래프 반환"""
        return self.graph


class SimpleSubWorkflow(BaseSubWorkflow):
    """간단한 서브 워크플로우 구현 예시"""
    
    def __init__(self, name: str):
        super().__init__(name)
    
    def _build_graph(self) -> StateGraph:
        """기본 워크플로우 그래프 구성"""
        workflow = StateGraph(SubWorkflowState)
        
        workflow.add_node("process", self._process_node)
        workflow.set_entry_point("process")
        workflow.add_edge("process", END)
        
        return workflow.compile()
    
    async def _process_node(self, state: SubWorkflowState) -> SubWorkflowState:
        """처리 노드"""
        # 기본 구현 - 서브클래스에서 오버라이드
        return {
            **state,
            "result": {"status": "completed", "data": state.get("input_data", {})}
        }
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """워크플로우 실행"""
        initial_state: SubWorkflowState = {
            "input_data": input_data,
            "mcp_tool_calls": [],
            "result": None,
            "error": None
        }
        
        result = await self.graph.ainvoke(initial_state)
        return result.get("result", {})



