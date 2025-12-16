"""메인 워크플로우 A"""
from typing import Dict, Any, Optional
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import JsonOutputParser
from utils.state import WorkflowState
from config import config
import json


class MainWorkflow:
    """메인 워크플로우 A - 질문 라우팅 및 최종 답변 생성"""
    
    def __init__(self, sub_workflows: Dict[str, Any]):
        self.sub_workflows = sub_workflows
        self.llm = ChatOpenAI(
            model=config.OPENAI_MODEL,
            temperature=config.OPENAI_TEMPERATURE,
            api_key=config.OPENAI_API_KEY
        )
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """메인 워크플로우 그래프 구성"""
        workflow = StateGraph(WorkflowState)
        
        workflow.add_node("analyze_question", self._analyze_question_node)
        workflow.add_node("route_to_workflow", self._route_to_workflow_node)
        workflow.add_node("generate_final_answer", self._generate_final_answer_node)
        
        workflow.set_entry_point("analyze_question")
        workflow.add_edge("analyze_question", "route_to_workflow")
        workflow.add_conditional_edges(
            "route_to_workflow",
            self._should_generate_answer,
            {
                "generate": "generate_final_answer",
                "end": END
            }
        )
        workflow.add_edge("generate_final_answer", END)
        
        return workflow.compile()
    
    async def _analyze_question_node(self, state: WorkflowState) -> WorkflowState:
        """질문 분석 노드 - LLM이 적절한 워크플로우 선택"""
        question = state.get("question", "")
        
        if not question:
            return {
                **state,
                "error": "질문이 제공되지 않았습니다."
            }
        
        # 사용 가능한 워크플로우 목록
        available_workflows = list(self.sub_workflows.keys())
        
        # LLM에게 워크플로우 선택 요청
        prompt = ChatPromptTemplate.from_messages([
            ("system", """당신은 사용자의 질문을 분석하여 적절한 워크플로우를 선택하는 어시스턴트입니다.
사용 가능한 워크플로우: {workflows}

다음 형식의 JSON으로 응답하세요:
{{
    "selected_workflow": "워크플로우 이름 또는 null",
    "reason": "선택 이유"
}}"""),
            ("human", "사용자 질문: {question}")
        ])
        
        parser = JsonOutputParser()
        
        try:
            chain = prompt | self.llm | parser
            result = await chain.ainvoke({
                "question": question,
                "workflows": ", ".join(available_workflows)
            })
            
            selected_workflow = result.get("selected_workflow")
            
            # 메시지 히스토리 업데이트
            messages = state.get("messages", [])
            messages.append({
                "role": "assistant",
                "content": f"선택된 워크플로우: {selected_workflow}, 이유: {result.get('reason', '')}"
            })
            
            return {
                **state,
                "selected_workflow": selected_workflow,
                "messages": messages
            }
        except Exception as e:
            return {
                **state,
                "error": f"질문 분석 중 오류 발생: {str(e)}"
            }
    
    async def _route_to_workflow_node(self, state: WorkflowState) -> WorkflowState:
        """워크플로우 라우팅 노드 - 선택된 서브 워크플로우 실행"""
        selected_workflow_name = state.get("selected_workflow")
        
        if not selected_workflow_name:
            return {
                **state,
                "workflow_result": {
                    "status": "skipped",
                    "message": "적절한 워크플로우를 찾을 수 없습니다."
                }
            }
        
        if selected_workflow_name not in self.sub_workflows:
            return {
                **state,
                "error": f"워크플로우 '{selected_workflow_name}'를 찾을 수 없습니다."
            }
        
        workflow = self.sub_workflows[selected_workflow_name]
        question = state.get("question", "")
        
        try:
            # 서브 워크플로우 실행
            input_data = {
                "query": question,
                "context": state.get("messages", [])
            }
            
            result = await workflow.execute(input_data)
            
            # 메시지 히스토리 업데이트
            messages = state.get("messages", [])
            messages.append({
                "role": "system",
                "content": f"워크플로우 '{selected_workflow_name}' 실행 완료: {json.dumps(result, ensure_ascii=False)}"
            })
            
            return {
                **state,
                "workflow_result": result,
                "messages": messages
            }
        except Exception as e:
            return {
                **state,
                "error": f"워크플로우 실행 중 오류 발생: {str(e)}"
            }
    
    def _should_generate_answer(self, state: WorkflowState) -> str:
        """최종 답변 생성 여부 결정"""
        if state.get("error"):
            return "end"
        
        workflow_result = state.get("workflow_result")
        if workflow_result and workflow_result.get("status") == "success":
            return "generate"
        
        return "end"
    
    async def _generate_final_answer_node(self, state: WorkflowState) -> WorkflowState:
        """최종 답변 생성 노드 - LLM이 워크플로우 결과를 바탕으로 최종 답변 생성"""
        question = state.get("question", "")
        workflow_result = state.get("workflow_result", {})
        messages = state.get("messages", [])
        
        # LLM에게 최종 답변 생성 요청
        prompt = ChatPromptTemplate.from_messages([
            ("system", """당신은 사용자의 질문에 대해 워크플로우 실행 결과를 바탕으로 최종 답변을 생성하는 어시스턴트입니다.
워크플로우 실행 결과를 참고하여 사용자에게 친절하고 정확한 답변을 제공하세요."""),
            MessagesPlaceholder(variable_name="history"),
            ("human", """사용자 질문: {question}

워크플로우 실행 결과:
{workflow_result}

위 정보를 바탕으로 사용자에게 최종 답변을 제공하세요.""")
        ])
        
        try:
            chain = prompt | self.llm
            response = await chain.ainvoke({
                "question": question,
                "workflow_result": json.dumps(workflow_result, ensure_ascii=False),
                "history": messages
            })
            
            final_answer = response.content if hasattr(response, 'content') else str(response)
            
            return {
                **state,
                "final_answer": final_answer,
                "messages": messages + [{"role": "assistant", "content": final_answer}]
            }
        except Exception as e:
            return {
                **state,
                "error": f"최종 답변 생성 중 오류 발생: {str(e)}"
            }
    
    async def run(self, question: str) -> Dict[str, Any]:
        """메인 워크플로우 실행"""
        initial_state: WorkflowState = {
            "question": question,
            "selected_workflow": None,
            "workflow_result": None,
            "final_answer": None,
            "error": None,
            "messages": []
        }
        
        result = await self.graph.ainvoke(initial_state)
        
        return {
            "question": result.get("question"),
            "selected_workflow": result.get("selected_workflow"),
            "final_answer": result.get("final_answer"),
            "workflow_result": result.get("workflow_result"),
            "error": result.get("error")
        }



