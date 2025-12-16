# 코드 개선 사항 분석

## 현재 코드의 불합리한 점

### 1. 중복 초기화 문제

**문제점**:
- `execute()` 메서드에서 `_initialize_tool()` 호출 (114줄)
- `_search_node()` 메서드에서도 `_initialize_tool()` 호출 (56줄)
- 같은 워크플로우 실행 시 두 번 초기화됨

**위치**: `agents/web_search_workflow.py`

```python
# 112줄: execute()에서 초기화
async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
    await self._initialize_tool()  # 첫 번째 초기화
    
# 54줄: _search_node()에서도 초기화
async def _search_node(self, state: SubWorkflowState) -> SubWorkflowState:
    await self._initialize_tool()  # 두 번째 초기화 (중복!)
```

**개선 방안**: `execute()`에서만 초기화하고, `_search_node()`에서는 체크만 수행

---

### 2. 매번 MCP 서버에 툴 목록 조회

**문제점**:
- `_initialize_tool()`이 호출될 때마다 MCP 서버에 `tools/list` 요청 전송
- 워크플로우 실행 시마다 네트워크 요청 발생 (비효율적)
- 툴 목록은 거의 변하지 않는데 매번 조회

**위치**: `agents/web_search_workflow.py:16-39`

```python
async def _initialize_tool(self):
    if self.mcp_tool is None:
        # 매번 서버에 요청 보냄
        tools = await get_available_mcp_tools(server_name=server_name)
```

**개선 방안**: 앱 시작 시 한 번만 조회하고 캐싱

---

### 3. mcp.json의 역할과 한계

**현재 상황**:
- `mcp.json`에는 **서버 정보만** 있음 (URL, command, headers 등)
- **어떤 툴이 있는지는 알 수 없음**
- 실제 툴 목록은 MCP 서버에 `tools/list` 요청을 보내야만 확인 가능

**mcp.json 구조**:
```json
{
  "mcpServers": {
    "context7": {
      "url": "https://mcp.context7.com/mcp",  // 서버 URL만 있음
      "headers": {}
    }
  }
}
```

**툴 정보 확인 방법**:
1. `mcp.json` 읽기 → 서버 목록 확인
2. 각 서버에 `initialize` 요청
3. `tools/list` 요청 → 실제 툴 목록 확인

**위치**: `mcp/config_loader.py`, `mcp/client.py`

---

### 4. 클라이언트 세션 관리 문제

**문제점**:
- `get_available_mcp_tools()`에서 클라이언트를 생성하고 `async with`로 사용
- `MCPTool`에 클라이언트를 저장하지만, 툴 호출 시마다 새로운 세션 생성
- 클라이언트는 캐싱되지만 세션은 매번 새로 생성됨

**위치**: `mcp/tools.py:58-63`

```python
async def _arun(self, query: str, ...):
    client = self.mcp_client or await get_mcp_client()
    
    async with client:  # 매번 새 세션 생성
        await client.initialize()  # 매번 초기화
```

**개선 방안**: 클라이언트 세션을 재사용하거나 연결 풀 사용

---

### 5. 서버 선택 로직이 하드코딩됨

**문제점**:
- 항상 첫 번째 서버(`servers[0]`)를 사용
- 여러 서버가 있어도 특정 서버를 지정할 수 없음
- 워크플로우별로 다른 서버를 사용할 수 없음

**위치**: `agents/web_search_workflow.py:28`

```python
# 첫 번째 서버에서 툴 조회 (또는 특정 서버 지정 가능)
server_name = servers[0]  # 하드코딩!
```

**개선 방안**: 설정 파일이나 환경 변수로 서버 지정 가능하도록

---

### 6. 툴 선택 로직이 불명확함

**문제점**:
- "search" 또는 "web"이 이름에 포함된 툴을 찾음
- 찾지 못하면 첫 번째 툴 사용
- 어떤 툴이 선택되었는지 로깅 없음

**위치**: `agents/web_search_workflow.py:31-39`

```python
# 웹 검색 관련 툴 찾기
for tool in tools:
    if "search" in tool.name.lower() or "web" in tool.name.lower():
        self.mcp_tool = tool
        break

# 툴을 찾지 못한 경우 첫 번째 툴 사용
if self.mcp_tool is None and tools:
    self.mcp_tool = tools[0]  # 예상치 못한 툴 사용 가능
```

**개선 방안**: 
- 툴 이름 매칭 로직 개선
- 선택된 툴 로깅
- 툴을 찾지 못한 경우 명확한 에러 처리

---

## 개선 제안

### 1. 툴 초기화 최적화

```python
# agents/web_search_workflow.py 개선안
class WebSearchWorkflow(BaseSubWorkflow):
    def __init__(self):
        super().__init__("web_search")
        self.mcp_tool: MCPTool = None
        self._tool_initialized = False  # 초기화 상태 플래그
    
    async def _ensure_tool_initialized(self):
        """툴이 초기화되지 않은 경우에만 초기화"""
        if not self._tool_initialized:
            await self._initialize_tool()
            self._tool_initialized = True
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        await self._ensure_tool_initialized()  # 한 번만 초기화
        # ...
    
    async def _search_node(self, state: SubWorkflowState) -> SubWorkflowState:
        await self._ensure_tool_initialized()  # 체크만 수행
        # ...
```

### 2. 앱 시작 시 툴 목록 캐싱

```python
# app.py 개선안
async def main():
    # 앱 시작 시 모든 MCP 툴 미리 로드
    from mcp.tools import get_available_mcp_tools
    from mcp.client import get_available_mcp_servers
    
    mcp_tools_cache = {}
    for server_name in get_available_mcp_servers():
        tools = await get_available_mcp_tools(server_name=server_name)
        mcp_tools_cache[server_name] = tools
    
    # 워크플로우에 캐시 전달
    sub_workflows = {
        "web_search": WebSearchWorkflow(mcp_tools_cache=mcp_tools_cache)
    }
```

### 3. 서버 및 툴 선택 설정화

```python
# config.py에 추가
MCP_SERVER_NAME: str = os.getenv("MCP_SERVER_NAME", "")  # 특정 서버 지정
MCP_TOOL_NAME: str = os.getenv("MCP_TOOL_NAME", "")  # 특정 툴 지정

# agents/web_search_workflow.py
async def _initialize_tool(self):
    server_name = config.MCP_SERVER_NAME or servers[0]
    tool_name = config.MCP_TOOL_NAME  # 특정 툴 지정 가능
```

---

## 요약

### 현재 동작 방식

1. **mcp.json**: 서버 목록만 제공 (URL, command 등)
2. **툴 정보**: MCP 서버에 `tools/list` 요청으로 확인
3. **초기화**: 워크플로우 실행 시마다 툴 목록 조회
4. **서버 선택**: 항상 첫 번째 서버 사용
5. **툴 선택**: 이름 패턴 매칭 또는 첫 번째 툴

### 개선이 필요한 부분

1. ✅ 중복 초기화 제거
2. ✅ 툴 목록 캐싱 (앱 시작 시 한 번만 조회)
3. ✅ 서버/툴 선택 설정화
4. ✅ 클라이언트 세션 재사용
5. ✅ 툴 선택 로직 개선 및 로깅

### mcp.json의 역할

- ✅ **서버 연결 정보**: URL, command, headers 등
- ❌ **툴 정보**: 포함되지 않음 (서버에 요청 필요)
- ✅ **초기 상태**: 어떤 서버가 있는지만 알 수 있음



