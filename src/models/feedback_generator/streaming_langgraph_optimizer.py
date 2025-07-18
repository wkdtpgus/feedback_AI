"""
스트리밍 LangGraph 최적화기

LangGraph를 사용하여 피드백 최적화 과정을 스트리밍 방식으로 구현한 모듈입니다.
이 모듈은 기존의 FeedbackOptimizer를 확장하여 실시간 스트리밍을 지원합니다.
"""

import os
import json
import logging
import difflib
import asyncio
from enum import Enum
from typing import TypedDict, List, Dict, Any, Optional, AsyncIterator, Union

from dotenv import load_dotenv
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_google_vertexai import ChatVertexAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from src.config.config import (
    GEMINI_MODEL,
    GEMINI_TEMPERATURE,
    FEEDBACK_OPTIMIZER_MAX_ITERATIONS,
    FEEDBACK_OPTIMIZER_REWRITE_THRESHOLD_SCORE,
)
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer
from src.prompts.feedback_rewrite_prompts import SYSTEM_INSTRUCTION, HUMAN_TEMPLATE
from src.models.feedback_generator.langgraph_optimizer import (
    FeedbackOptimizer, 
    GraphNodes,
    FeedbackOptimizationState,
)
from src.utils.schema import FeedbackEvaluation
from src.utils.mock_db import MockDB
from src.utils.debug_utils import Debugger

load_dotenv()

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("streaming_feedback_optimizer")


class StreamingFeedbackOptimizer(FeedbackOptimizer):
    """
    LangGraph 기반 스트리밍을 지원하는 피드백 최적화기
    
    FeedbackOptimizer 클래스를 확장하여 LangGraph의 스트리밍 기능을 활용한
    비동기 스트리밍 피드백 최적화 워크플로우를 제공합니다.
    """
    
    def __init__(self, llm=None, scoring_engine=None, max_iterations=None, rewrite_threshold_score=None, debug_mode: bool = False):
        """
        스트리밍 피드백 최적화기를 초기화합니다.
        
        Args:
            llm: 언어 모델 (기본값: Gemini)
            scoring_engine: 피드백 점수 평가 엔진 (기본값: FeedbackScorer)
            max_iterations: 최대 반복 횟수 (기본값: 설정 파일 값)
            rewrite_threshold_score: 재작성 중단 점수 임계점 (기본값: 설정 파일 값)
            debug_mode: 디버그 모드 활성화 여부
        """
        # 기본 클래스 초기화
        super().__init__(debug_mode=debug_mode)
        
        # 커스텀 설정이 있으면 덮어쓰기
        if llm:
            self.llm = llm
            # 리라이트 체인 재생성
            self.rewrite_chain = (
                ChatPromptTemplate.from_messages(
                    [("system", SYSTEM_INSTRUCTION), ("human", HUMAN_TEMPLATE)]
                )
                | self.llm
                | StrOutputParser()
            )
            
        if scoring_engine:
            self.scorer = scoring_engine
            
        if max_iterations:
            self.max_iterations = max_iterations
            
        if rewrite_threshold_score:
            self.rewrite_threshold_score = rewrite_threshold_score
        
        # 스트리밍 그래프는 따로 생성
        self.streaming_graph = self._create_streaming_graph()
        logger.info("스트리밍 피드백 최적화 LangGraph가 성공적으로 생성되었습니다.")
    
    def optimize_feedback(
        self, 
        scoring_result_state: Dict[str, Any], 
        stream: bool = False
    ) -> Union[Dict[str, Any], AsyncIterator[Dict[str, Any]]]:
        """
        피드백을 최적화하고 결과를 반환합니다.
        
        Args:
            scoring_result_state: 피드백 평가 결과 상태
            stream: 스트리밍 모드 활성화 여부
            
        Returns:
            스트리밍 모드가 True면 AsyncIterator, 아니면 최적화 결과 Dict 반환
        """
        # 기본 동작은 기존 클래스와 동일
        if not stream:
            return super().optimize_feedback(scoring_result_state, stream=False)
        
        # 스트리밍 모드: _stream_optimization_results 대신 streaming_graph 사용
        return self._stream_optimization_results(scoring_result_state)

    async def _stream_optimization_results(
        self, initial_state: FeedbackOptimizationState
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        피드백 최적화 과정을 스트리밍 방식으로 실행합니다.
        부모 클래스의 _stream_optimization_results를 사용합니다.
        
        Args:
            initial_state: 초기 최적화 상태
            
        Yields:
            스트리밍 상태 업데이트 이벤트
        """
        # 부모 클래스의 스트리밍 메서드를 사용
        async for event in super()._stream_optimization_results(initial_state):
            yield event
    
    def _create_streaming_graph(self) -> StateGraph:
        """
        스트리밍을 지원하는 LangGraph 워크플로우를 생성합니다.
        기존 _create_graph와 동일한 노드 구성을 유지하되, 비동기 스트리밍을 지원합니다.
        
        Returns:
            컴파일된 StateGraph 객체
        """
        workflow = StateGraph(FeedbackOptimizationState)
        
        # --- 비동기 노드 구현 ---
        
        # 스코어 피드백 노드
        async def score_feedback_streaming(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
            """피드백 평가 노드 - 기존 _score_feedback과 동일한 로직"""
            # 동기식 스코어링을 사용하고 상태만 반환
            return self._score_feedback(state)
            
        # 피드백 재작성 노드
        async def rewrite_feedback_streaming(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
            """피드백 재작성 노드 - 비동기 재작성 사용"""
            # _rewrite_feedback_async를 사용하여 스트리밍 처리
            # 이 함수는 이미 비동기 제너레이터이므로 마지막 상태만 반환
            async for new_state in self._rewrite_feedback_async(state):
                # 스트리밍 중에는 상태를 계속 업데이트
                if not new_state.get("streaming_in_progress", True):
                    # 스트리밍이 완료되면 최종 상태 반환
                    return new_state
            # 만약 여기까지 도달하면 기본 상태 반환
            return state
            
        # 차이점 생성 노드
        async def generate_diff_streaming(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
            """차이점 생성 노드 - 기존 _generate_diff와 동일한 로직"""
            # 동기식 함수를 사용
            return self._generate_diff(state)
        
        # 노드 추가 (스트리밍 지원 버전) - 직접 비동기 함수를 노드로 추가
        workflow.add_node(GraphNodes.SCORE_FEEDBACK, score_feedback_streaming)
        workflow.add_node(GraphNodes.REWRITE_FEEDBACK, rewrite_feedback_streaming)
        workflow.add_node(GraphNodes.GENERATE_DIFF, generate_diff_streaming)
        
        # 시작점은 REWRITE_FEEDBACK (기존 로직과 동일)
        workflow.add_edge(START, GraphNodes.REWRITE_FEEDBACK)
        
        # REWRITE_FEEDBACK -> SCORE_FEEDBACK -> 조건부 분기
        workflow.add_edge(GraphNodes.REWRITE_FEEDBACK, GraphNodes.SCORE_FEEDBACK)
        
        # SCORE_FEEDBACK에서 재작성 필요 여부에 따라 분기
        workflow.add_conditional_edges(
            GraphNodes.SCORE_FEEDBACK,
            lambda state, result: "rewrite" if state.get("needs_rewrite", True) and state.get("iteration", 0) < self.max_iterations else "end",
            {
                "rewrite": GraphNodes.REWRITE_FEEDBACK,  # 재작성 필요
                "end": GraphNodes.GENERATE_DIFF,  # 종료 및 결과 생성
            },
        )
        
        # GENERATE_DIFF -> END
        workflow.add_edge(GraphNodes.GENERATE_DIFF, END)
        
        # 그래프 컴파일 및 반환
        return workflow.compile()