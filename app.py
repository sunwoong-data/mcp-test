"""메인 애플리케이션 진입점"""
import asyncio
import sys
from config import config
from workflows.main_workflow import MainWorkflow
from agents.web_search_workflow import WebSearchWorkflow


async def main():
    """메인 함수"""
    # 설정 유효성 검사
    try:
        config.validate()
    except ValueError as e:
        print(f"설정 오류: {e}", file=sys.stderr)
        sys.exit(1)
    
    # MCP 서버 정보 출력
    try:
        from mcp.client import get_available_mcp_servers
        mcp_servers = get_available_mcp_servers()
        if mcp_servers:
            print(f"연결된 MCP 서버: {', '.join(mcp_servers)}")
        else:
            print("경고: MCP 서버를 찾을 수 없습니다. mcp.json 파일을 확인하세요.")
    except Exception as e:
        print(f"MCP 서버 확인 중 오류: {e}")
    
    # 서브 워크플로우 초기화
    sub_workflows = {
        "web_search": WebSearchWorkflow()
    }
    
    # 메인 워크플로우 초기화
    main_workflow = MainWorkflow(sub_workflows)
    
    print("\nLangGraph MCP 통합 시스템이 시작되었습니다.")
    print("종료하려면 'quit' 또는 'exit'를 입력하세요.\n")
    
    # 대화형 루프
    while True:
        try:
            question = input("질문을 입력하세요: ").strip()
            
            if not question:
                continue
            
            if question.lower() in ['quit', 'exit', 'q']:
                print("시스템을 종료합니다.")
                break
            
            print("\n처리 중...")
            
            # 워크플로우 실행
            result = await main_workflow.run(question)
            
            # 결과 출력
            print("\n" + "="*50)
            if result.get("error"):
                print(f"오류: {result['error']}")
            else:
                if result.get("selected_workflow"):
                    print(f"선택된 워크플로우: {result['selected_workflow']}")
                
                if result.get("final_answer"):
                    print(f"\n답변:\n{result['final_answer']}")
                elif result.get("workflow_result"):
                    print(f"\n결과:\n{result['workflow_result']}")
            
            print("="*50 + "\n")
        
        except KeyboardInterrupt:
            print("\n\n시스템을 종료합니다.")
            break
        except Exception as e:
            print(f"\n오류 발생: {str(e)}", file=sys.stderr)
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

