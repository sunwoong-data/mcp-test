"""LangGraph State 정의"""
from typing import TypedDict, Optional, Any, Dict, List


class WorkflowState(TypedDict):
    """메인 워크플로우 State"""
    question: str  # 사용자 질문
    selected_workflow: Optional[str]  # 선택된 워크플로우 이름
    workflow_result: Optional[Dict[str, Any]]  # 서브 워크플로우 실행 결과
    final_answer: Optional[str]  # 최종 답변
    error: Optional[str]  # 에러 메시지
    messages: List[Dict[str, Any]]  # 대화 메시지 히스토리


class SubWorkflowState(TypedDict):
    """서브 워크플로우 State"""
    input_data: Dict[str, Any]  # 입력 데이터
    mcp_tool_calls: List[Dict[str, Any]]  # MCP 툴 호출 기록
    result: Optional[Dict[str, Any]]  # 워크플로우 실행 결과
    error: Optional[str]  # 에러 메시지



