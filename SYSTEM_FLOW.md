# LangGraph MCP 통합 시스템 플로우

## 예시 질문
**"Python의 최신 버전은 무엇인가요?"**

## 전체 흐름도

```
사용자 질문 입력
    ↓
app.py: main() → main_workflow.run()
    ↓
workflows/main_workflow.py: MainWorkflow.run()
    ├─→ analyze_question_node (LLM이 워크플로우 선택)
    ├─→ route_to_workflow_node (선택된 워크플로우 실행)
    │       └─→ agents/web_search_workflow.py: WebSearchWorkflow.execute()
    │               ├─→ _search_node (MCP 툴 호출)
    │               │       └─→ mcp/tools.py: MCPTool._arun()
    │               │               └─→ mcp/client.py: MCPClient.call_tool()
    │               │                       └─→ MCP 서버 (mcp.json의 context7)
    │               └─→ _process_results_node (결과 처리)
    └─→ generate_final_answer_node (최종 답변 생성)
    ↓
결과 반환 및 출력
```

## 단계별 상세 흐름

### 1. 애플리케이션 시작 (`app.py`)

```python
# app.py:9-35
async def main():
    # 설정 검증
    config.validate()
    
    # MCP 서버 확인
    mcp_servers = get_available_mcp_servers()  # mcp.json 읽기
    
    # 워크플로우 초기화
    sub_workflows = {"web_search": WebSearchWorkflow()}
    main_workflow = MainWorkflow(sub_workflows)
```

**파일**: `app.py`  
**함수**: `main()`  
**역할**: 시스템 초기화 및 워크플로우 준비

---

### 2. 질문 분석 (`workflows/main_workflow.py`)

```python
# workflows/main_workflow.py:46-99
async def _analyze_question_node(state):
    # LLM에게 질문 분석 요청
    result = await chain.ainvoke({
        "question": "Python의 최신 버전은 무엇인가요?",
        "workflows": "web_search"
    })
    # 결과: {"selected_workflow": "web_search", "reason": "..."}
```

**파일**: `workflows/main_workflow.py`  
**함수**: `_analyze_question_node()`  
**역할**: LLM이 질문을 분석하여 적절한 워크플로우 선택

---

### 3. 워크플로우 라우팅 (`workflows/main_workflow.py`)

```python
# workflows/main_workflow.py:101-148
async def _route_to_workflow_node(state):
    workflow = self.sub_workflows["web_search"]  # WebSearchWorkflow 인스턴스
    result = await workflow.execute({
        "query": "Python의 최신 버전은 무엇인가요?",
        "context": [...]
    })
```

**파일**: `workflows/main_workflow.py`  
**함수**: `_route_to_workflow_node()`  
**역할**: 선택된 워크플로우 실행

---

### 4. 서브 워크플로우 실행 (`agents/web_search_workflow.py`)

```python
# agents/web_search_workflow.py:112-136
async def execute(input_data):
    # MCP 툴 초기화
    await self._initialize_tool()
    
    # 워크플로우 그래프 실행
    result = await self.graph.ainvoke(initial_state)
```

**파일**: `agents/web_search_workflow.py`  
**함수**: `execute()`  
**역할**: 웹 검색 워크플로우 실행

---

### 5. MCP 툴 초기화 (`agents/web_search_workflow.py`)

```python
# agents/web_search_workflow.py:16-39
async def _initialize_tool():
    # mcp.json에서 서버 목록 조회
    servers = get_available_mcp_servers()  # ["time", "context7"]
    
    # context7 서버에서 툴 목록 조회
    tools = await get_available_mcp_tools(server_name="context7")
    
    # 검색 관련 툴 찾기
    self.mcp_tool = tools[0]  # 예: "web_search" 툴
```

**파일**: `agents/web_search_workflow.py`  
**함수**: `_initialize_tool()`  
**역할**: MCP 서버에서 사용할 툴 준비

**관련 파일**:
- `mcp/config_loader.py`: `load_mcp_config()` - mcp.json 읽기
- `mcp/client.py`: `get_mcp_client()` - MCP 클라이언트 생성
- `mcp/tools.py`: `get_available_mcp_tools()` - 툴 목록 조회

---

### 6. 검색 노드 실행 (`agents/web_search_workflow.py`)

```python
# agents/web_search_workflow.py:54-92
async def _search_node(state):
    query = "Python의 최신 버전은 무엇인가요?"
    
    # MCP 툴 호출
    search_result = await self.mcp_tool._arun(query)
```

**파일**: `agents/web_search_workflow.py`  
**함수**: `_search_node()`  
**역할**: MCP 툴을 사용하여 검색 수행

---

### 7. MCP 툴 실행 (`mcp/tools.py`)

```python
# mcp/tools.py:42-104
async def _arun(query):
    client = await get_mcp_client("context7")
    
    async with client:
        await client.initialize()  # MCP 서버 초기화
        
        # 툴 호출
        async for chunk in client.call_tool("web_search", {"query": query}):
            results.append(chunk)
```

**파일**: `mcp/tools.py`  
**함수**: `MCPTool._arun()`  
**역할**: LangChain 툴 인터페이스로 MCP 툴 래핑

---

### 8. MCP 클라이언트 툴 호출 (`mcp/client.py`)

```python
# mcp/client.py:98-118
async def call_tool(tool_name, arguments):
    # JSON-RPC 2.0 요청 생성
    request = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": "web_search",
            "arguments": {"query": "Python의 최신 버전은 무엇인가요?"}
        }
    }
    
    # HTTP POST 요청 전송
    async with self.session.post(url, json=request) as response:
        result = await response.json()
```

**파일**: `mcp/client.py`  
**함수**: `MCPClient.call_tool()`  
**역할**: MCP 서버에 JSON-RPC 2.0 요청 전송

**MCP 서버**: `mcp.json`의 `context7` 서버 (`https://mcp.context7.com/mcp`)

---

### 9. 결과 처리 (`agents/web_search_workflow.py`)

```python
# agents/web_search_workflow.py:94-110
async def _process_results_node(state):
    # 검색 결과 정제
    processed_result = {
        "query": "Python의 최신 버전은 무엇인가요?",
        "search_result": "...",
        "status": "success",
        "processed": True
    }
```

**파일**: `agents/web_search_workflow.py`  
**함수**: `_process_results_node()`  
**역할**: 검색 결과 정제 및 가공

---

### 10. 최종 답변 생성 (`workflows/main_workflow.py`)

```python
# workflows/main_workflow.py:161-199
async def _generate_final_answer_node(state):
    # 워크플로우 결과를 바탕으로 LLM이 최종 답변 생성
    response = await chain.ainvoke({
        "question": "Python의 최신 버전은 무엇인가요?",
        "workflow_result": {"status": "success", "data": {...}},
        "history": [...]
    })
    
    final_answer = response.content
    # "Python의 최신 버전은 3.12.x입니다..."
```

**파일**: `workflows/main_workflow.py`  
**함수**: `_generate_final_answer_node()`  
**역할**: 워크플로우 결과를 바탕으로 사용자 친화적인 최종 답변 생성

---

### 11. 결과 출력 (`app.py`)

```python
# app.py:57-70
result = await main_workflow.run(question)

print(f"선택된 워크플로우: {result['selected_workflow']}")  # web_search
print(f"답변:\n{result['final_answer']}")  # 최종 답변 출력
```

**파일**: `app.py`  
**함수**: `main()`  
**역할**: 최종 결과를 사용자에게 출력

---

## 주요 파일 및 역할

| 파일 | 역할 |
|------|------|
| `app.py` | 애플리케이션 진입점, 사용자 인터페이스 |
| `workflows/main_workflow.py` | 메인 워크플로우 A - 질문 분석, 라우팅, 최종 답변 생성 |
| `agents/web_search_workflow.py` | 서브 워크플로우 B - 웹 검색 수행 |
| `mcp/client.py` | MCP 클라이언트 - MCP 서버와 통신 |
| `mcp/tools.py` | MCP 툴 래퍼 - LangChain 툴 인터페이스 제공 |
| `mcp/config_loader.py` | MCP 설정 로더 - mcp.json 파일 읽기 |
| `mcp.json` | MCP 서버 설정 파일 |

## 데이터 흐름

```
사용자 질문 (str)
    ↓
WorkflowState {
    question: "Python의 최신 버전은 무엇인가요?",
    selected_workflow: "web_search",
    workflow_result: {...},
    final_answer: "Python의 최신 버전은..."
}
    ↓
최종 답변 출력
```



