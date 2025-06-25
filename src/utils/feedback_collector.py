import os
import json
import base64
import requests
from datetime import datetime
from typing import Dict, Any, Optional, Union
import streamlit as st

class GitHubFeedbackCollector:
    """사용자 피드백을 파일로 수집하는 클래스"""
    
    def __init__(self):
        # GitHub 설정
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.repo_owner = os.getenv("GITHUB_REPO_OWNER", "reversemountain-dev-team")
        self.repo_name = os.getenv("GITHUB_REPO_NAME", "Orblit_AI")
        self.base_url = "https://api.github.com"
        
    def is_configured(self) -> bool:
        """GitHub 설정이 완료되었는지 확인"""
        return bool(self.github_token and self.repo_owner and self.repo_name)
    
    def test_github_connection(self) -> bool:
        """
        GitHub 연결 테스트
        
        Returns:
            bool: 연결 성공 여부
        """
        if not self.is_configured():
            return False
            
        try:
            headers = {
                "Authorization": f"token {self.github_token}",
                "Accept": "application/vnd.github.v3+json"
            }
            
            # 저장소 정보 가져오기
            url = f"{self.base_url}/repos/{self.repo_owner}/{self.repo_name}"
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            
            return True
            
        except requests.exceptions.RequestException:
            return False
    
    def _save_to_github(self, content: str, filename: str, folder_path: str = "data/user_feedback") -> bool:
        """
        GitHub 저장소에 파일을 생성/업데이트
        
        Args:
            content: 파일 내용
            filename: 파일명
            folder_path: 저장소 내 폴더 경로
            
        Returns:
            bool: 성공 여부
        """
        if not self.is_configured():
            return False
            
        try:
            # 파일 경로 생성
            file_path = f"{folder_path}/{filename}"
            
            # 파일 내용을 base64로 인코딩
            content_encoded = base64.b64encode(content.encode('utf-8')).decode('utf-8')
            
            # GitHub API 요청 데이터
            data = {
                "message": f"Add user feedback: {filename}",
                "content": content_encoded,
                "branch": "main"  # 또는 현재 브랜치
            }
            
            # API 요청 헤더
            headers = {
                "Authorization": f"token {self.github_token}",
                "Accept": "application/vnd.github.v3+json"
            }
            
            # GitHub API URL
            url = f"{self.base_url}/repos/{self.repo_owner}/{self.repo_name}/contents/{file_path}"
            
            # 파일이 이미 존재하는지 확인
            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                # 파일이 존재하면 SHA 값을 가져와서 업데이트
                existing_file = response.json()
                data["sha"] = existing_file["sha"]
            
            # 파일 생성/업데이트 요청
            response = requests.put(url, headers=headers, json=data)
            response.raise_for_status()
            
            return True
            
        except requests.exceptions.RequestException as e:
            st.error(f"GitHub 저장 중 오류가 발생했습니다: {str(e)}")
            return False
        except Exception as e:
            st.error(f"예상치 못한 오류가 발생했습니다: {str(e)}")
            return False
        
    def _convert_analysis_result_to_dict(self, analysis_result: Any) -> Dict[str, Any]:
        """
        분석 결과 객체를 상세한 딕셔너리로 변환
        
        Args:
            analysis_result: 스코어러에서 반환된 분석 결과 객체
            
        Returns:
            Dict[str, Any]: 변환된 딕셔너리
        """
        try:
            result_dict = {
                "model_type": "unknown",
                "total_score": 0,
                "categories": []
            }
            
            # Claude/Gemini 결과 처리 (Pydantic 모델)
            if hasattr(analysis_result, 'final_score'):
                result_dict["model_type"] = "Claude/Gemini"
                result_dict["total_score"] = analysis_result.final_score
                
                if hasattr(analysis_result, 'categories') and analysis_result.categories:
                    for category in analysis_result.categories:
                        category_dict = {
                            "category": category.category,
                            "total_score": category.total_score,
                            "items": []
                        }
                        
                        if hasattr(category, 'items') and category.items:
                            for item in category.items:
                                item_dict = {
                                    "item": getattr(item, 'item', 'Unknown'),
                                    "score": getattr(item, 'score', 0),
                                    "reason": getattr(item, 'reason', 'No reason provided')
                                }
                                category_dict["items"].append(item_dict)
                        
                        result_dict["categories"].append(category_dict)
            
            # GPT 결과 처리
            elif hasattr(analysis_result, 'total_score'):
                result_dict["model_type"] = "GPT"
                result_dict["total_score"] = analysis_result.total_score
                
                # GPT 카테고리 속성들
                category_attrs = [
                    "objective_focus",
                    "positive_tone", 
                    "future_orientation",
                    "specificity",
                    "clarity",
                    "recipient_adaptation"
                ]
                
                for category_attr in category_attrs:
                    if hasattr(analysis_result, category_attr):
                        category_obj = getattr(analysis_result, category_attr)
                        if category_obj:
                            category_dict = {
                                "category": category_attr,
                                "total_score": getattr(category_obj, 'total_score', getattr(category_obj, 'score', 0)),
                                "reason": getattr(category_obj, 'reason', 'No reason provided'),
                                "items": []
                            }
                            
                            # 세부 항목들 처리
                            if hasattr(category_obj, 'items') and category_obj.items:
                                if isinstance(category_obj.items, list):
                                    # 리스트 형태의 items
                                    for item in category_obj.items:
                                        item_dict = {
                                            "item": getattr(item, 'item', 'Unknown'),
                                            "score": getattr(item, 'score', 0),
                                            "reason": getattr(item, 'reason', 'No reason provided')
                                        }
                                        category_dict["items"].append(item_dict)
                                else:
                                    # 딕셔너리 형태의 items
                                    for item_key, item_data in category_obj.items.items():
                                        if isinstance(item_data, dict):
                                            item_name = item_data.get("item", item_key.replace("_", " ").title())
                                        else:
                                            item_name = getattr(item_data, "item", item_key.replace("_", " ").title())
                                        
                                        item_dict = {
                                            "item": item_name,
                                            "score": getattr(item_data, 'score', item_data.get('score', 0) if isinstance(item_data, dict) else 0),
                                            "reason": getattr(item_data, 'reason', item_data.get('reason', 'No reason provided') if isinstance(item_data, dict) else 'No reason provided')
                                        }
                                        category_dict["items"].append(item_dict)
                            
                            result_dict["categories"].append(category_dict)
            
            return result_dict
            
        except Exception as e:
            st.warning(f"분석 결과 변환 중 오류: {str(e)}")
            return {
                "model_type": "unknown",
                "total_score": 0,
                "categories": [],
                "error": str(e),
                "raw_result": str(analysis_result)
            }
    
    def create_feedback_issue(
        self, 
        feedback_type: str,
        feedback_content: str,
        user_email: Optional[str] = None,
        analysis_result: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        피드백을 GitHub 저장소에 파일로 저장 (상세한 분석 결과 포함)
        
        Args:
            feedback_type: 피드백 유형 (버그 리포트, 기능 제안, 일반 피드백 등)
            feedback_content: 피드백 내용
            user_email: 사용자 이메일 (선택사항)
            analysis_result: 분석 결과 (선택사항)
        
        Returns:
            bool: 성공 여부
        """
        try:
            # 분석 결과를 상세하게 변환
            processed_analysis = None
            if analysis_result:
                # 딕셔너리 형태로 전달된 경우
                if isinstance(analysis_result, dict):
                    if "detailed_result" in analysis_result:
                        # 상세한 분석 결과 객체가 포함된 경우
                        detailed_result = analysis_result["detailed_result"]
                        processed_analysis = {
                            "basic_info": {
                                "feedback_text": analysis_result.get("feedback_text"),
                                "score": analysis_result.get("score"),
                                "categories_count": analysis_result.get("categories")
                            },
                            "detailed_analysis": self._convert_analysis_result_to_dict(detailed_result)
                        }
                    else:
                        # 기본 정보만 있는 경우
                        processed_analysis = analysis_result
                else:
                    # 분석 결과 객체를 직접 받은 경우
                    processed_analysis = self._convert_analysis_result_to_dict(analysis_result)
            
            feedback_data = {
                "timestamp": datetime.now().isoformat(),
                "feedback_type": feedback_type,
                "feedback_content": feedback_content,
                "user_email": user_email,
                "analysis_result": processed_analysis
            }
            
            # 파일명 생성 (타임스탬프 기반)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"feedback_{timestamp}.json"
            
            # JSON 문자열로 변환
            json_content = json.dumps(feedback_data, ensure_ascii=False, indent=2)
            
            # GitHub에 저장
            if self.is_configured():
                github_success = self._save_to_github(json_content, filename)
                if github_success:
                    st.success(f"피드백이 GitHub 저장소에 저장되었습니다: data/user_feedback/{filename}")
                    github_url = f"https://github.com/{self.repo_owner}/{self.repo_name}/blob/main/data/user_feedback/{filename}"
                    st.info(f"[저장된 파일 확인하기]({github_url})")
                    return True
                else:
                    st.error("GitHub 저장에 실패했습니다.")
                    return False
            else:
                st.error("GitHub 설정이 완료되지 않았습니다. 환경 변수를 확인해주세요.")
                st.error("필요한 환경 변수: GITHUB_TOKEN, GITHUB_REPO_OWNER, GITHUB_REPO_NAME")
                return False
            
        except Exception as e:
            st.error(f"피드백 저장 중 오류가 발생했습니다: {str(e)}")
            return False
    
    def save_local_feedback(
        self,
        feedback_type: str,
        feedback_content: str,
        user_email: Optional[str] = None,
        analysis_result: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        GitHub 저장소에 피드백 저장 (create_feedback_issue와 동일)
        
        Returns:
            bool: 성공 여부
        """
        return self.create_feedback_issue(feedback_type, feedback_content, user_email, analysis_result) 