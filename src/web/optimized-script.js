// Supabase 설정
const supabaseUrl = 'https://yqspxsisehileqisodtr.supabase.co';
const supabaseKey = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inlxc3B4c2lzZWhpbGVxaXNvZHRyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTI0MDA4NjYsImV4cCI6MjA2Nzk3Njg2Nn0.lTboqV5l3mSgZLGjv5zkZ6RAkLIdvjIoubUifxluSwk';
let supabase;

// 전역 상태 관리
const state = {
    selectedRecipient: '',
    selectedStrengths: [],
    selectedImprovements: [],
    selectedTasks: [],
    aiOptimizationEnabled: false,
    feedbackScore: null,
    scoreAnalysisData: null,
    isScoreAnalyzed: false,
    // AI 추천 관련
    hasFeedbackContent: false,
    hasSelectedTasks: false,
    recommendationTimer: null,
    isRecommendationShown: false,
    lastActivityTime: Date.now(),
    lastFeedbackContent: '', // 마지막 피드백 내용 저장
    optimizationResult: null, // 최적화 결과 저장
    isOptimizationCompleted: false, // AI 최적화 완료 여부
    originalFeedbackBeforeOptimization: '' // 최적화 전 원본 피드백 내용
};

// DOM 로드 완료 후 초기화
document.addEventListener('DOMContentLoaded', function() {
    try {
        // Supabase 클라이언트 초기화
        if (window.supabase) {
            supabase = window.supabase.createClient(supabaseUrl, supabaseKey);
            console.log('Supabase 클라이언트가 성공적으로 초기화되었습니다.');
        } else {
            console.warn('Supabase 라이브러리가 로드되지 않았습니다. 로컬 스토리지를 사용합니다.');
        }
    } catch (error) {
        console.error('Supabase 초기화 오류:', error);
    }

    initializeApp();
});

// 앱 초기화
function initializeApp() {
    setupEventListeners();
    updateTaskPanelTitle();
    initializeDefaultSelections();
    loadFeedbackHistory();
    loadUserTasks(); // 사용자별 태스크 로드
    
    // 최적화 알림 초기 상태 설정 (숨김)
    hideOptimizationNotice();
}

// 이벤트 리스너 설정
function setupEventListeners() {
    // 피드백 대상자 선택
    const recipientSelect = document.getElementById('recipientSelect');
    if (recipientSelect) {
        recipientSelect.addEventListener('change', handleRecipientChange);
    }

    // 피드백 내용 입력 감지
    const feedbackContent = document.getElementById('feedbackContent');
    if (feedbackContent) {
        feedbackContent.addEventListener('input', handleFeedbackContentChange);
        feedbackContent.addEventListener('focus', resetRecommendationTimer);
        feedbackContent.addEventListener('blur', () => {
            console.log('텍스트 영역 blur 이벤트 발생');
            checkRecommendationConditions();
        });
    }

    // 태그 선택 이벤트
    setupTagSelection();

    // AI 토글 이벤트
    const aiToggle = document.getElementById('aiToggle');
    if (aiToggle) {
        aiToggle.addEventListener('change', handleAiToggleChange);
    }

    // 태스크 관련 이벤트
    setupTaskEvents();

    // 세그먼트 컨트롤
    setupSegmentControl();

    // 액션 버튼
    setupActionButtons();

    // 피드백 액션 버튼
    setupFeedbackActions();

    // 점수 상세 진단 탭
    setupScoreAnalysisTab();

    // 전역 활동 감지
    setupActivityDetection();

    // 피드백 최적화 모달 설정
    setupOptimizationModal();
    
    // 점수 비교 탭 설정
    setupScoreComparisonTab();
}

// 핵심가치 선택 이벤트 설정
function setupTagSelection() {
    // 강점 체크박스 이벤트 설정
    const strengthCheckboxes = document.querySelectorAll('input[name="strength"]');
    strengthCheckboxes.forEach(checkbox => {
        checkbox.addEventListener('change', (e) => {
            handleValueSelection(e.target.value, 'strength', e.target.checked);
        });
    });

    // 개선 영역 체크박스 이벤트 설정
    const improvementCheckboxes = document.querySelectorAll('input[name="improvement"]');
    improvementCheckboxes.forEach(checkbox => {
        checkbox.addEventListener('change', (e) => {
            handleValueSelection(e.target.value, 'improvement', e.target.checked);
        });
    });
}

// 핵심가치 선택 처리 함수
function handleValueSelection(value, type, isChecked) {
    const currentCheckbox = document.querySelector(`input[name="${type}"][value="${value}"]`);
    const currentOptionItem = currentCheckbox ? currentCheckbox.closest('.option-item') : null;

    // 추천 표시는 유지 (제거하지 않음)
    // if (currentOptionItem) {
    //     currentOptionItem.classList.remove('recommended');
    // }

    if (isChecked) {
        // 체크된 경우: 해당 배열에 추가하고 반대편에서 같은 값 비활성화
        if (type === 'strength') {
            if (!state.selectedStrengths.includes(value)) {
                state.selectedStrengths.push(value);
            }
            // 현재 아이템에 selected 클래스 추가
            if (currentOptionItem) {
                currentOptionItem.classList.add('selected');
            }
            // 개선 영역에서 같은 값을 비활성화
            disableValueInOppositeArea(value, 'improvement');
        } else if (type === 'improvement') {
            if (!state.selectedImprovements.includes(value)) {
                state.selectedImprovements.push(value);
            }
            // 현재 아이템에 selected 클래스 추가
            if (currentOptionItem) {
                currentOptionItem.classList.add('selected');
            }
            // 강점 영역에서 같은 값을 비활성화
            disableValueInOppositeArea(value, 'strength');
        }
    } else {
        // 체크 해제된 경우: 해당 배열에서 제거하고 반대편에서 같은 값 활성화
        if (type === 'strength') {
            removeFromArray(state.selectedStrengths, value);
            // 현재 아이템에서 selected 클래스 제거
            if (currentOptionItem) {
                currentOptionItem.classList.remove('selected');
            }
            // 개선 영역에서 같은 값을 활성화
            enableValueInOppositeArea(value, 'improvement');
        } else if (type === 'improvement') {
            removeFromArray(state.selectedImprovements, value);
            // 현재 아이템에서 selected 클래스 제거
            if (currentOptionItem) {
                currentOptionItem.classList.remove('selected');
            }
            // 강점 영역에서 같은 값을 활성화
            enableValueInOppositeArea(value, 'strength');
        }
    }

    console.log('선택된 강점:', state.selectedStrengths);
    console.log('선택된 개선점:', state.selectedImprovements);
}

// 반대편 영역에서 값 비활성화
function disableValueInOppositeArea(value, oppositeType) {
    const selector = `input[name="${oppositeType}"][value="${value}"]`;
    const checkbox = document.querySelector(selector);
    if (checkbox) {
        const optionItem = checkbox.closest('.option-item');
        if (optionItem) {
            optionItem.classList.add('disabled');
            checkbox.disabled = true;
        }
    }
}

// 반대편 영역에서 값 활성화
function enableValueInOppositeArea(value, oppositeType) {
    const selector = `input[name="${oppositeType}"][value="${value}"]`;
    const checkbox = document.querySelector(selector);
    if (checkbox) {
        const optionItem = checkbox.closest('.option-item');
        if (optionItem) {
            optionItem.classList.remove('disabled');
            checkbox.disabled = false;
        }
    }
}

// 배열에서 값 제거
function removeFromArray(array, value) {
    const index = array.indexOf(value);
    if (index > -1) {
        array.splice(index, 1);
    }
}

// 태스크 이벤트 설정
function setupTaskEvents() {
    const tasksContent = document.querySelector('.tasks-content');
    if (tasksContent) {
        tasksContent.addEventListener('click', handleTaskAction);
        tasksContent.addEventListener('change', handleTaskCheckboxChange);
    }
}

// 태스크 액션 처리
function handleTaskAction(e) {
    if (e.target.classList.contains('task-action')) {
        const action = e.target.getAttribute('data-action');
        const taskItem = e.target.closest('.task-item');
        const taskLabel = taskItem.querySelector('.task-label').textContent;
        const previousTasksCount = state.selectedTasks.length;

        if (action === 'add') {
            taskItem.classList.add('selected');
            e.target.setAttribute('data-action', 'remove');
            e.target.textContent = '-';
            e.target.style.color = '#fa5252';
            
            if (!state.selectedTasks.includes(taskLabel)) {
                state.selectedTasks.push(taskLabel);
            }
        } else if (action === 'remove') {
            taskItem.classList.remove('selected');
            e.target.setAttribute('data-action', 'add');
            e.target.textContent = '+';
            e.target.style.color = '#868e96';
            
            removeFromArray(state.selectedTasks, taskLabel);
        }

        // 업무내역 선택 상태 업데이트
        const previousHasSelectedTasks = state.hasSelectedTasks;
        state.hasSelectedTasks = state.selectedTasks.length > 0;
        
        // 업무내역이 실제로 변경되었을 때만 추천 숨기기
        if ((previousTasksCount !== state.selectedTasks.length || previousHasSelectedTasks !== state.hasSelectedTasks) && state.isRecommendationShown) {
            hideRecommendations();
        }
        
        checkRecommendationConditions();
        // 태스크 선택/해제 시에는 즉시 타이머 시작하지 않음 (조건 만족 시 자동 시작)

        console.log('선택된 태스크:', state.selectedTasks);
    }
}

// 태스크 체크박스 변경 처리
function handleTaskCheckboxChange(e) {
    if (e.target.type === 'checkbox') {
        const taskItem = e.target.closest('.task-item');
        if (e.target.checked) {
            taskItem.classList.add('completed');
        } else {
            taskItem.classList.remove('completed');
        }
    }
}

// 세그먼트 컨트롤 설정
function setupSegmentControl() {
    const segments = document.querySelectorAll('.segment');
    segments.forEach(segment => {
        segment.addEventListener('click', () => {
            segments.forEach(s => s.classList.remove('active'));
            segment.classList.add('active');
            
            const tab = segment.getAttribute('data-tab');
            console.log('선택된 탭:', tab);
            // 여기에 탭 변경 로직 추가 가능
        });
    });
}

// 액션 버튼 설정
function setupActionButtons() {
    const submitBtn = document.getElementById('submitBtn');
    const cancelBtn = document.getElementById('cancelBtn');

    if (submitBtn) {
        submitBtn.addEventListener('click', handleSubmitFeedback);
    }

    if (cancelBtn) {
        cancelBtn.addEventListener('click', handleCancel);
    }
}

// 피드백 액션 버튼 설정
function setupFeedbackActions() {
    const scoreBtn = document.getElementById('scoreBtn');
    const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');

    if (scoreBtn) {
        scoreBtn.addEventListener('click', handleFeedbackScore);
    }

    if (aiOptimizeBtn) {
        aiOptimizeBtn.addEventListener('click', handleAiOptimize);
    }
}

// 피드백 대상자 변경 처리
function handleRecipientChange(e) {
    state.selectedRecipient = e.target.value;
    updateTaskPanelTitle();
    console.log('선택된 대상자:', state.selectedRecipient);
    
    // 대상자 변경 시 업무내역 다시 로드
    loadUserTasks();
}

// 태스크 패널 제목 업데이트
function updateTaskPanelTitle() {
    const taskPanelTitle = document.getElementById('taskPanelTitle');
    if (taskPanelTitle && state.selectedRecipient) {
        const displayName = getUserDisplayName(state.selectedRecipient);
        taskPanelTitle.textContent = `${displayName}의 업무내역`;
    }
}

// 사용자 ID에서 표시 이름 가져오기
function getUserDisplayName(userId) {
    const userMap = {
        'kim_joon_hee': '김준희님',
        'jang_se_hyeon': '장세현님', 
        'kim_min_seo': '김민서님',
        'park_ji_hoon': '박지훈님'
    };
    return userMap[userId] || userId;
}

// AI 토글 변경 처리
function handleAiToggleChange(e) {
    state.aiOptimizationEnabled = e.target.checked;
    console.log('AI 최적화 활성화:', state.aiOptimizationEnabled);
    
    if (state.aiOptimizationEnabled) {
        showNotification('AI 최적화가 활성화되었습니다. 선택한 핵심가치가 반영됩니다.', 'success');
    }
}

// 기본 선택사항 초기화
function initializeDefaultSelections() {
    // 모든 체크박스 초기화 (기본 선택 없음)
    const allCheckboxes = document.querySelectorAll('input[name="strength"], input[name="improvement"]');
    allCheckboxes.forEach(checkbox => {
        checkbox.checked = false;
        const optionItem = checkbox.closest('.option-item');
        if (optionItem) {
            optionItem.classList.remove('disabled', 'selected', 'recommended');
        }
        checkbox.disabled = false;
    });

    // 상태 초기화
    state.selectedStrengths = [];
    state.selectedImprovements = [];

    // 분석 결과 텍스트 숨기기
    document.getElementById('strengthAnalysisText').classList.remove('show');
    document.getElementById('improvementAnalysisText').classList.remove('show');
    
    // ai-recommended 클래스 제거
     document.querySelectorAll('.option-item.ai-recommended').forEach(item => {
        item.classList.remove('ai-recommended');
    });

    // AI 최적화 버튼을 기본적으로 비활성화
    const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');
    if (aiOptimizeBtn) {
        aiOptimizeBtn.disabled = true;
    }
}

// 점수 상세 진단 탭 설정
function setupScoreAnalysisTab() {
    const closeTabBtn = document.getElementById('closeTabBtn');
    if (closeTabBtn) {
        closeTabBtn.addEventListener('click', closeScoreAnalysisTab);
    }
}

// 피드백 최적화 탭 설정
function setupOptimizationModal() {
    const closeOptimizationBtn = document.getElementById('closeOptimizationTabBtn');
    const applyOptimizationBtn = document.getElementById('applyOptimizationBtn');
    const cancelOptimizationBtn = document.getElementById('cancelOptimizationBtn');

    if (closeOptimizationBtn) {
        closeOptimizationBtn.addEventListener('click', closeOptimizationTab);
    }

    if (applyOptimizationBtn) {
        applyOptimizationBtn.addEventListener('click', applyOptimizedFeedback);
    }

    if (cancelOptimizationBtn) {
        cancelOptimizationBtn.addEventListener('click', closeOptimizationTab);
    }
}

// 피드백 점수 확인 - 통합 스트리밍 API 사용 (스코어링 + 개선계획)
async function handleFeedbackScore() {
    const feedbackContent = document.getElementById('feedbackContent').value;
    
    if (!state.selectedRecipient) {
        showNotification('피드백 대상자를 먼저 선택해주세요.', 'error');
        return;
    }

    if (!feedbackContent.trim()) {
        showNotification('피드백 내용을 입력해주세요.', 'error');
        return;
    }

    // 기존 점수 분석 데이터 완전 초기화
    console.log('새로운 점수 분석 시작 - 기존 데이터 초기화');
    state.scoreAnalysisData = null;
    state.feedbackScore = null;
    state.isScoreAnalyzed = false;
    window.currentScoreCategories = [];
    
    // 기존 차트 및 개선 계획 DOM 요소 초기화
    const scoreChart = document.getElementById('scoreChart');
    const improvementPlanContent = document.getElementById('improvementPlanContent');
    const improvementPlanSection = document.getElementById('improvementPlanSection');
    
    if (scoreChart) {
        scoreChart.innerHTML = '';
    }
    if (improvementPlanContent) {
        improvementPlanContent.innerHTML = '';
    }
    if (improvementPlanSection) {
        improvementPlanSection.style.display = 'none';
    }

    // 총점 계산 중 상태 시작
    setTotalScoreCalculating(true);

    // 기존 최적화 결과 보존
    const existingOptimizationResult = state.optimizationResult;

    // 검증 통과 후 탭을 열고 로딩 상태 표시
    openScoreAnalysisTab(true); // isLoading = true
    
    try {
        // 통합 스트리밍 API 호출 (스코어링 + 개선계획)
        const response = await fetch('http://localhost:8000/api/score-and-stream-plan', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                feedback_text: feedbackContent.trim(),
                recipient_id: state.selectedRecipient || 'default_user',
                selected_tasks: state.selectedTasks
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        // ReadableStream을 사용하여 스트리밍 처리
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        
        let buffer = '';
        let scoringCompleted = false;
        
        while (true) {
            const { done, value } = await reader.read();
            
            if (done) {
                console.log('통합 스트리밍 완료');
                break;
            }
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\\n');
            buffer = lines.pop() || ''; // 마지막 불완전한 라인 보관
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));
                        console.log('통합 스트리밍 메시지 수신:', data);
                        await handleUnifiedStreamMessage(data, existingOptimizationResult);
                        
                        if (data.type === 'scoring_result') {
                            scoringCompleted = true;
                        }
                    } catch (e) {
                        console.error('통합 스트리밍 메시지 파싱 실패:', e, 'Line:', line);
                    }
                }
            }
        }
        
        if (scoringCompleted) {
            showNotification('피드백 점수 분석 및 개선 계획 생성이 완료되었습니다!', 'success');
        }
        
    } catch (error) {
        console.error('Error in unified score and stream:', error);
        
        // 총점 계산 중 상태 해제 (에러 발생 시)
        setTotalScoreCalculating(false);
        
        // API 연결 실패 시 모의 데이터로 폴백
        const score = calculateMockFeedbackScore(feedbackContent);
        state.feedbackScore = score;
        state.isScoreAnalyzed = true;
        
        // 기존 최적화 결과 복원
        if (existingOptimizationResult) {
            state.optimizationResult = existingOptimizationResult;
        }
        
        showScoreDataInTab();
        displayScoreResults(score);
        updateButtonStates();
        await showAnalysisAndRecommendations();
        
        // 에러 시에도 폴백 개선 계획 표시
        const mockResult = { summary: "1. 피드백의 구체성을 높여 실행 가능한 개선 방안을 제시합니다.\n2. 상대방의 입장을 고려한 건설적인 톤으로 수정합니다.\n3. 강점과 개선점의 균형을 맞춰 동기부여 효과를 높입니다." };
        await displayImprovementPlanFromResult(mockResult);
        
        showNotification('피드백 점수가 분석되었습니다! (로컬 모드)', 'warning');
    }
}

// 카테고리 이름 번역
function translateCategoryName(categoryName) {
    const translations = {
        'Goal and Outcome Focus': '목표 및 결과 중심성',
        'Tone and Manner': '톤 앤 매너', 
        'Specificity and Concreteness': '구체성과 명확성',
        'Clarity and Structure': '명료성과 구조화',
        'Recipient Adaptation': '수신자 맥락 반영',
        'Future Orientation and Actionability': '미래지향성과 실행 가능성'
    };
    return translations[categoryName] || categoryName;
}

// 점수에 따른 색상 결정 - 그라데이션 배경 사용
function getScoreColor(score) {
    if (score >= 3) return 'linear-gradient(90deg, #51cf66, #8ce99a)'; // 초록색 그라데이션
    if (score >= 2) return 'linear-gradient(90deg, #fd7e14, #ffa94d)'; // 주황색 그라데이션  
    return 'linear-gradient(90deg, #fa5252, #ff8787)'; // 빨간색 그라데이션
}

// 분석 결과 표시 및 AI 추천 스타일 적용
async function showAnalysisAndRecommendations() {
    // 스마트 추천 로직으로 추천 핵심가치 얻기 (실제 AI API 호출)
    const recommendations = await getSmartRecommendations();
    
    // 1. 분석 결과 텍스트 표시
    const strengthText = document.getElementById('strengthAnalysisText');
    const improvementText = document.getElementById('improvementAnalysisText');
    
    if (recommendations.strengths && recommendations.strengths.length > 0) {
        strengthText.textContent = `핵심가치 분석 결과, ${recommendations.strengths.join(', ')}이(가) 돋보입니다.`;
        strengthText.classList.add('show');
    }
    
    if (recommendations.improvements && recommendations.improvements.length > 0) {
        improvementText.textContent = `핵심가치 분석 결과, ${recommendations.improvements.join(', ')}을(를) 개선할 수 있습니다.`;
        improvementText.classList.add('show');
    }

    // 2. 모든 버튼에서 ai-recommended 클래스 제거
    document.querySelectorAll('.option-item.ai-recommended').forEach(item => {
        item.classList.remove('ai-recommended');
    });

    // 3. AI 추천 핵심가치에 ai-recommended 클래스 추가
    if (recommendations.strengths) {
        recommendations.strengths.forEach(value => {
            const strengthOption = document.querySelector(`.strength-option input[value="${value}"]`);
            if (strengthOption) {
                strengthOption.closest('.option-item').classList.add('ai-recommended');
            }
        });
    }

    if (recommendations.improvements) {
        recommendations.improvements.forEach(value => {
            const improvementOption = document.querySelector(`.improvement-option input[value="${value}"]`);
            if (improvementOption) {
                improvementOption.closest('.option-item').classList.add('ai-recommended');
            }
        });
    }
}

// 실제 피드백 점수 계산 (6개 카테고리 × 5개 세부 기준 = 30점 만점)
function calculateMockFeedbackScore(content) {
    let totalScore = 0;
    const categories = [];
    
    // 1. Goal and Outcome Focus (목표 및 결과 중심성) - 5점
    const goalScore = calculateGoalAndOutcomeFocus(content);
    totalScore += goalScore;
    categories.push({
        name: "목표 및 결과 중심성",
        score: goalScore,
        maxScore: 5,
        color: getScoreColor(goalScore)
    });
    
    // 2. Tone and Manner (표현의 톤과 자세) - 5점
    const toneScore = calculateToneAndManner(content);
    totalScore += toneScore;
    categories.push({
        name: "톤 앤 매너", 
        score: toneScore,
        maxScore: 5,
        color: getScoreColor(toneScore)
    });
    
    // 3. Specificity and Concreteness (실행가능성) - 5점
    const specificityScore = calculateSpecificityAndConcreteness(content);
    totalScore += specificityScore;
    categories.push({
        name: "구체성과 명확성",
        score: specificityScore,
        maxScore: 5,
        color: getScoreColor(specificityScore)  
    });
    
    // 4. Clarity and Structure (감정적 태도) - 5점
    const clarityScore = calculateClarityAndStructure(content);
    totalScore += clarityScore;
    categories.push({
        name: "명료성과 구조화",
        score: clarityScore,
        maxScore: 5,
        color: getScoreColor(clarityScore)
    });
    
    // 5. Recipient Adaptation (수용적 입장성) - 5점  
    const adaptationScore = calculateRecipientAdaptation(content);
    totalScore += adaptationScore;
    categories.push({
        name: "수신자 맥락 반영",
        score: adaptationScore,
        maxScore: 5,
        color: getScoreColor(adaptationScore)
    });
    
    // 6. Future Orientation (미래지향성) - 5점
    const futureScore = calculateFutureOrientation(content);
    totalScore += futureScore;
    categories.push({
        name: "미래지향성과 실행 가능성",
        score: futureScore,
        maxScore: 5,
        color: getScoreColor(futureScore)
    });
    
    // 전역 변수에 저장하여 차트에서 사용
    window.currentScoreCategories = categories;
    
    return Math.min(30, totalScore);
}

// 1. 목표 및 결과 중심성 평가
function calculateGoalAndOutcomeFocus(content) {
    let score = 0;
    
    // 결과 중심 표현
    if (/\d+%|\d+점|\d+건|\d+회|증가|감소|향상|달성/.test(content)) score += 1;
    
    // 목표 연결성
    if (/목표|KPI|지표|성과|프로젝트|업무/.test(content)) score += 1;
    
    // 행동과 결과 연결
    if (/때문에|으로 인해|결과적으로|덕분에/.test(content)) score += 1;
    
    // 행동 지향적 언어
    if (/했습니다|수행했습니다|진행했습니다|완료했습니다/.test(content) && 
        !/성격|성향|타입|스타일/.test(content)) score += 1;
        
    // 실행 가능한 지침
    if (/다음에는|앞으로|~하면|방법|절차/.test(content)) score += 1;
    
    return score;
}

// 2. 표현의 톤과 자세 평가
function calculateToneAndManner(content) {
    let score = 0;
    
    // 존중하는 언어
    if (!/비난|잘못|문제|실패/.test(content) || /노력|시도|개선/.test(content)) score += 1;
    
    // 격려/인정
    if (/좋았습니다|훌륭|우수|잘|성공|노고|수고/.test(content)) score += 1;
    
    // 협력적 톤
    if (/함께|같이|우리|팀/.test(content)) score += 1;
    
    // 받아들이기 쉬운 피드백
    if (!/반드시|꼭|무조건/.test(content) && /생각|의견|제안/.test(content)) score += 1;
    
    // 자기성찰 촉진
    if (/어떻게 생각|의견은|방법은/.test(content)) score += 1;
    
    return score;
}

// 3. 구체성과 명확성 평가
function calculateSpecificityAndConcreteness(content) {
    let score = 0;
    
    // 구체적 예시
    if (/예를 들어|구체적으로|실제로|~에서|~할 때/.test(content)) score += 1;
    
    // 개선점 명시
    if (/방법|절차|단계|과정/.test(content)) score += 1;
    
    // 구체적 수치/기준
    if (/\d+일|\d+시간|\d+번|\d+%|\d+점/.test(content)) score += 1;
    
    // 업무 단계 구분
    if (/초안|진행중|완료|검토|피드백/.test(content)) score += 1;
    
    // 모호한 표현 회피
    if (!/좀|약간|대충|그냥|뭔가/.test(content)) score += 1;
    
    return score;
}

// 4. 명확성과 구조 평가  
function calculateClarityAndStructure(content) {
    let score = 0;
    
    // 쉬운 언어 사용
    if (content.split(' ').length / content.split('.').length < 15) score += 1; // 문장당 평균 단어 수
    
    // 논리적 흐름
    if (/먼저|그 다음|마지막으로|또한|하지만/.test(content)) score += 1;
    
    // 중복 표현 없음
    if (content.length > 50 && !/(같은|동일한).{0,10}\1/.test(content)) score += 1;
    
    // 이중 부정 회피
    if (!/않지 않|없지 않|안 되지 않/.test(content)) score += 1;
    
    // 읽기 쉬운 길이
    if (content.split('.').length >= 3 && content.split('.').every(s => s.length < 100)) score += 1;
    
    return score;
}

// 5. 수용자 적응성 평가
function calculateRecipientAdaptation(content) {
    let score = 0;
    
    // 역할 고려 (기본적인 평가만)
    if (/업무|담당|역할|책임/.test(content)) score += 1;
    
    // 경험 수준 고려
    if (/처음|초보|경험|숙련/.test(content)) score += 1;
    
    // 자원 상황 고려  
    if (/시간|일정|리소스|예산/.test(content)) score += 1;
    
    // 업무 맥락 반영
    if (/프로젝트|상황|배경|환경/.test(content)) score += 1;
    
    // 이전 피드백 언급
    if (/이전|지난번|전에|과거/.test(content)) score += 1;
    
    return score;  
}

// 6. 미래 지향성과 실행가능성 평가
function calculateFutureOrientation(content) {
    let score = 0;
    
    // 기대 표현
    if (/기대|확신|믿습니다|가능할|할 수 있을/.test(content)) score += 1;
    
    // 개선 아이디어 제시
    if (/제안|추천|권장|고려/.test(content)) score += 1;
    
    // 실행 가능성
    if (!/불가능|어려울|힘들/.test(content) && /가능|실현|달성/.test(content)) score += 1;
    
    // 장기적 성장 관점
    if (/성장|발전|향상|발달|커리어/.test(content)) score += 1;
    
    // 전략적 자기 개발
    if (/계획|목표|전략|로드맵/.test(content)) score += 1;
    
    return score;
}


// 점수 결과 표시
function displayScoreResults(score) {
    // 총점 계산 완료 상태로 업데이트
    setTotalScoreCalculating(false);
    
    // 총점 표시 업데이트 (애니메이션과 함께)
    const totalScoreDisplay = document.getElementById('totalScoreDisplay');
    if (totalScoreDisplay) {
        // 카운트업 애니메이션
        animateScoreCountUp(0, score, totalScoreDisplay);
    }

    // 핵심가치 분석 결과 표시
    const analysisResult = document.getElementById('analysisResult');
    if (analysisResult) {
        analysisResult.style.display = 'flex';
    }

    // 추천 핵심가치 애니메이션 시작 (점수 표시 후 약간의 딜레이)
    setTimeout(() => {
        console.log('점수 확인 후 추천 핵심가치 애니메이션 시작');
        const recommended = getRecommendedValues();
        showRecommendedValues(recommended);
    }, 800);
}


// 총점 계산 중 상태 설정
function setTotalScoreCalculating(isCalculating) {
    const totalScoreBadge = document.getElementById('totalScoreBadge');
    const totalScoreDisplay = document.getElementById('totalScoreDisplay');
    
    if (totalScoreBadge && totalScoreDisplay) {
        if (isCalculating) {
            totalScoreBadge.classList.add('calculating');
            totalScoreDisplay.textContent = '총점: 계산중...';
        } else {
            totalScoreBadge.classList.remove('calculating');
        }
    }
}

// 점수 카운트업 애니메이션
function animateScoreCountUp(start, end, element) {
    const duration = 1000; // 1초
    const startTime = performance.now();
    
    element.classList.add('animating');
    
    function updateCount(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        // Ease-out 애니메이션 효과
        const easeOutProgress = 1 - Math.pow(1 - progress, 3);
        const currentScore = Math.round(start + (end - start) * easeOutProgress);
        
        element.textContent = `총점: ${currentScore}점`;
        
        if (progress < 1) {
            requestAnimationFrame(updateCount);
        } else {
            element.classList.remove('animating');
        }
    }
    
    requestAnimationFrame(updateCount);
}

// 버튼 상태 업데이트
function updateButtonStates() {
    const scoreBtn = document.getElementById('scoreBtn');
    const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');
    
    if (scoreBtn && state.isScoreAnalyzed) {
        scoreBtn.classList.remove('btn-primary');
        scoreBtn.classList.add('btn-secondary');
        scoreBtn.classList.add('analyzed');
        
        // 버튼 클릭 이벤트를 점수 상세 진단으로 변경
        scoreBtn.removeEventListener('click', handleFeedbackScore);
        scoreBtn.addEventListener('click', () => openScoreAnalysisTab(false)); // 이미 분석 완료
    }
    
    if (aiOptimizeBtn && state.isScoreAnalyzed) {
        aiOptimizeBtn.disabled = false;
    }
}

// 점수 상세 진단 탭 열기
function openScoreAnalysisTab(isLoading = false) {
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    const mainContainer = document.querySelector('.main-container');
    const chartLoader = scoreAnalysisTab.querySelector('.chart-loader');
    const contentWrapper = scoreAnalysisTab.querySelector('.analysis-content-wrapper');

    if (!scoreAnalysisTab || !mainContainer || !chartLoader || !contentWrapper) {
        console.error('점수 상세 진단 탭의 필수 요소를 찾을 수 없습니다.');
        return;
    }

    // 다른 탭이 열려있으면 닫기
    const optimizationTab = document.getElementById('feedbackOptimizationTab');
    if (optimizationTab && optimizationTab.classList.contains('open')) {
        optimizationTab.classList.remove('open');
    }

    // 탭과 컨테이너 확장
    scoreAnalysisTab.classList.add('open');
    mainContainer.classList.add('expanded');

    if (isLoading) {
        chartLoader.style.display = 'flex';
        // 점수 분석 점 애니메이션 시작
        startDotsAnimation('scoreAnalysisDotsAnimation');
        // 개선 계획 섹션은 준비만 함 (스트리밍은 handleFeedbackScore에서 담당)
        populateImprovementPlan();
    } else {
        chartLoader.style.display = 'none';
        // 점수 분석 점 애니메이션 중지
        stopDotsAnimation('scoreAnalysisDotsAnimation');
        
        // 데이터가 이미 분석된 경우, 차트와 내용을 채움
        if (state.isScoreAnalyzed) {
            populateScoreChart();
            // 개선 계획 섹션을 다시 보이게 함
            const improvementPlanSection = document.getElementById('improvementPlanSection');
            if (improvementPlanSection) {
                improvementPlanSection.style.display = 'block';
            }
        }
    }
}

// 탭에 실제 점수 데이터 표시
function showScoreDataInTab() {
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    const chartLoader = scoreAnalysisTab.querySelector('.chart-loader');

    if (chartLoader) {
        chartLoader.style.display = 'none';
        // 점수 분석 점 애니메이션 중지
        stopDotsAnimation('scoreAnalysisDotsAnimation');
        populateScoreChart();
        // 개선 계획은 이미 스트리밍 중이므로 별도 처리 안함
    }
}

// 평가 기준 데이터 반환 함수
function getCriteriaData(categoryName) {
    const criteriaMap = {
        '목표 및 결과 중심성': {
            description: '피드백을 평가할 때 개인의 특성보다는 목표와 결과에 집중합니다. 객관적인 결과물이 개인의 행동과 얼마나 잘 연결되는지 평가합니다.',
            items: [
                {
                    name: '결과 중심성 (Result-Centered Expression)',
                    description: '피드백이 구체적인 \'결과물\' 또는 그 구성 요소를 직접 언급하는가?'
                },
                {
                    name: '업무 목표와 연결 (Goal Connection)',
                    description: '피드백 내용이 조직원의 \'업무 목표\' 또는 \'프로젝트 목표\'와 명확히 연결되는가?'
                },
                {
                    name: '성과/비성과 근거 언급 (Objective Data Utilization)',
                    description: '피드백에 객관적인 \'수치\', \'데이터\', 또는 \'사실\'이 근거로 제시되는가?'
                },
                {
                    name: '개인이 아닌 행위 지적 (Behavior-Oriented Language)',
                    description: '피드백이 조직원의 개선 가능한 \'행위\'를 지적하는가? (개인 성향/태도 제외)'
                },
                {
                    name: '실행 가능한 가이드 (Actionable Guidance)',
                    description: '피드백이 수신자에게 특정 \'행동\'을 통해 \'즉각적 변화\'를 유도하는가?'
                }
            ]
        },
        '톤 앤 매너': {
            description: '건설적이고 존중하는 어조로 긍정적인 피드백 문화를 조성합니다.',
            items: [
                {
                    name: '존중하는 언어 (Respectful Language)',
                    description: '피드백에 \'비난\'하거나 \'감정\'을 표현하는 단어나 문장이 없는가?'
                },
                {
                    name: '격려 및 인정 (Encouragement/Recognition)',
                    description: '수신자의 노력이나 장점을 진심으로 인정하고 격려하는가?'
                },
                {
                    name: '협력적 어조 (Cooperative Tone)',
                    description: '"같이 해결하자"는 협력적 분위기로 전달되는가?'
                },
                {
                    name: '수용 가능한 표현 (Easy to Accept Feedback)',
                    description: '방어적 반응을 유발하지 않고 수용하기 쉬운 어조인가?'
                },
                {
                    name: '자기 성찰 유도 (Fostering Self-Reflection)',
                    description: '스스로 개선 방안을 도출하도록 유도하는가? (예: 질문형 어투)'
                }
            ]
        },
        '구체성과 명확성': {
            description: '피드백은 내용과 맥락 측면에서 명확하고 오해의 여지가 없도록 구체적인 근거와 예시를 포함합니다.',
            items: [
                {
                    name: '구체적 사례 제시 (Concrete Examples)',
                    description: '실제 사례, 상황, 이벤트를 기반으로 설명하는가?'
                },
                {
                    name: '개선점 명시 (Improvement Point Specification)',
                    description: '개선 사항이 구체적으로 제시되어 있는가?'
                },
                {
                    name: '수치/기준 사용 (Using Specific Figures/Standards)',
                    description: '수치, 퍼센트, 마감일 등 구체적 기준이 포함되어 있는가?'
                },
                {
                    name: '업무 단계 구분 (Business Stage Classification)',
                    description: '기획안, 초안, 최종 등 업무 단계에 맞는 맥락이 반영되어 있는가?'
                },
                {
                    name: '모호한 표현 회피 (Avoiding Vague Statements)',
                    description: '모호하고 추상적인 표현 사용을 피하는가?'
                }
            ]
        },
        '명료성과 구조화': {
            description: '문장과 문단의 전달력 측면에서 수신자가 쉽게 이해할 수 있도록 명확하고 체계적인 표현을 사용합니다.',
            items: [
                {
                    name: '쉬운 언어 사용 (Easy Language Use)',
                    description: '업무적 영역 외 전문 용어나 어려운 단어를 과도하게 쓰지 않고 이해하기 쉬운 언어로 작성되었는가?'
                },
                {
                    name: '논리적 흐름 (Logical Flow)',
                    description: '문장 내 주어와 서술어가 일치하며, 문장들의 배열과 구성도 논리적 일관성 있는가? 배경 → 관찰 → 영향 → 제안 순의 논리 흐름 지향'
                },
                {
                    name: '중복 없는 표현 (No Overlapping Expression)',
                    description: '중복 없이 간결하고 핵심만 담고 있는가?'
                },
                {
                    name: '이중 부정 회피 (Double Negation Avoidance)',
                    description: '부정이 중복되어 의미가 모호해지지 않는가?'
                },
                {
                    name: '가독성 높은 분량 (Easy-to-Read Lengthy)',
                    description: '긴 문장은 문단 구분 또는 시각적 구성을 통해 가독성을 확보했는가?'
                }
            ]
        },
        '수신자 맥락 반영': {
            description: '수신자의 역할, 경험, 상황을 충분히 고려한 피드백을 제공합니다.',
            items: [
                {
                    name: '역할 고려 (Recipient\'s Role Consideration)',
                    description: '수신자의 고유한 직무와 책임에 맞는 내용인가?'
                },
                {
                    name: '경험 수준 고려 (Recipient\'s Experience Level)',
                    description: '피드백이 수신자의 경력 수준에 맞는 기대를 포함하는가?'
                },
                {
                    name: '자원 제약 고려 (Resource Situation Consideration)',
                    description: '피드백이 인력 배분, 시간 가용성, 자금 및 장비 자원 등 현재 조직 내 구체적 자원과 물리적 조건의 제한 사항을 명확히 언급하거나 현실적인 상황을 반영하는가?'
                },
                {
                    name: '과업 상황 반영 (Task Context Reflection)',
                    description: '피드백이 프로젝트의 중단 여부, 변화, 태스크별 노트와 댓글, 팀 관련 데이터 등 조직과 환경 전반에 걸친 다양한 맥락을 포괄적으로 언급하거나 반영하는가?'
                },
                {
                    name: '피드백 이력 반영 (Feedback History Reference)',
                    description: '피드백에 조직원의 \'이전 피드백\' 내용 또는 그에 대한 \'개선 노력\'이 명시적으로 언급되는가?'
                }
            ]
        },
        '미래지향성과 실행 가능성': {
            description: '즉각적인 개선뿐 아니라 장기적인 성장까지 연결되도록 유도합니다.',
            items: [
                {
                    name: '기대 표현 (Expression of Expectation)',
                    description: '미래에 대한 긍정적인 기대와 신뢰를 표현하는가?'
                },
                {
                    name: '미래지향적 개선 제안 (Future-Oriented Improvement Proposal)',
                    description: '피드백이 당장의 개선사항을 넘어, 향후 유사한 과제나 상황에서 더 나은 전략을 취할 수 있도록 사고방식 또는 접근법을 제시하는가?'
                },
                {
                    name: '실행 가능성 고려 (Possibility of Execution)',
                    description: '피드백에서 제시된 목표나 방안이 조직원의 \'현실적 상황\'에서 실제로 \'실행 가능\'한가?'
                },
                {
                    name: '장기적 성장 연결 (Long-term Growth Perspective)',
                    description: '피드백이 수신자의 \'장기적인 역량 강화\'나 \'커리어 성장\'과 연결되는 내용을 포함하는가?'
                },
                {
                    name: '전략적 자기 개발 유도 (Strategic Self-Development)',
                    description: '수신자가 주도적으로 성장 계획을 세울 수 있도록 스스로 \'문제 해결 방안\'을 \'모색\'하거나 \'결정\'하도록 유도하는가?'
                }
            ]
        }
    };
    
    return criteriaMap[categoryName] || {
        description: '해당 카테고리의 평가 기준을 찾을 수 없습니다.',
        items: []
    };
}

// 토글 함수
function toggleScoreItem(headerElement) {
    const scoreItem = headerElement.closest('.score-item');
    const isCollapsed = scoreItem.classList.contains('collapsed');
    
    if (isCollapsed) {
        scoreItem.classList.remove('collapsed');
        scoreItem.classList.add('expanded');
    } else {
        scoreItem.classList.remove('expanded');
        scoreItem.classList.add('collapsed');
    }
}

// 점수 차트에 데이터 채우기 (실제 계산된 점수 사용)  
function populateScoreChart() {
    console.log('=== populateScoreChart 시작 ===');
    
    const totalScoreBadge = document.querySelector('.total-score');
    const scoreChart = document.getElementById('scoreChart');
    
    if (!scoreChart) {
        console.error('점수 차트 컨테이너를 찾을 수 없습니다.');
        return;
    }
    
    if (totalScoreBadge && state.feedbackScore) {
        totalScoreBadge.textContent = `총점: ${state.feedbackScore}점`;
        console.log('총점 설정 완료:', state.feedbackScore);
    }
    
    // 실제 계산된 카테고리별 점수 데이터 사용
    const scoreData = window.currentScoreCategories || [];
    
    if (scoreData.length === 0) {
        console.warn('점수 데이터가 없습니다.');
        scoreChart.innerHTML = '<p style="text-align: center; color: #868e96;">점수 데이터를 불러올 수 없습니다.</p>';
        return;
    }
    
    // 점수 차트 동적 생성
    scoreChart.innerHTML = '';
    
    scoreData.forEach((data, index) => {
        const scoreItem = document.createElement('div');
        scoreItem.className = 'score-item collapsed';
        
        const percentage = (data.score / data.maxScore) * 100;
        
        // 평가 기준 데이터 생성
        const criteriaData = getCriteriaData(data.name);
        
        // 헤더용 점수 도트 생성 (5개 고정)
        const headerDots = Array.from({length: 5}, (_, idx) => {
            const hasScore = data.detailScores && data.detailScores[idx] === 1;
            const dotClass = hasScore ? 'header-dot filled' : 'header-dot empty';
            return `<span class="${dotClass}"></span>`;
        }).join('');

        scoreItem.innerHTML = `
            <div class="score-item-header" onclick="toggleScoreItem(this)">
                <span class="score-item-name">${data.name}</span>
                <div class="header-dots-container">
                    ${headerDots}
                </div>
            </div>
            <div class="score-progress">
                <div class="score-bar" style="width: ${percentage}%; background: ${data.color};"></div>
            </div>
            <div class="score-item-details" style="--color: ${data.color};">
                <div class="details-header">평가 기준</div>
                <div class="criteria-description">${criteriaData.description}</div>
                <div class="criteria-items">
                    ${criteriaData.items.map((item, idx) => {
                        const itemScore = data.detailScores && data.detailScores[idx] !== undefined ? data.detailScores[idx] : 0;
                        const dotClass = itemScore === 1 ? 'criteria-dot filled' : 'criteria-dot empty';
                        const scoreClass = itemScore === 1 ? 'score-high' : 'score-low';
                        console.log(`항목 ${idx}: ${item.name}, 점수: ${itemScore}, 클래스: ${dotClass}`);
                        return `
                        <div class="criteria-item ${scoreClass}">
                            <div class="criteria-item-header">
                                <span class="${dotClass}"></span>
                                <div class="criteria-item-name">${item.name}</div>
                            </div>
                            <div class="criteria-item-description">${item.description}</div>
                        </div>
                        `;
                    }).join('')}
                </div>
            </div>
        `;
        
        scoreChart.appendChild(scoreItem);
        console.log(`점수 항목 생성 완료 ${index}: ${data.name} (${data.score}/${data.maxScore})`);
    });
    
    console.log('=== populateScoreChart 완료 ===');
}

// 개선 계획에 데이터 채우기 - 항상 스트리밍으로 처리
function populateImprovementPlan() {
    const improvementPlanSection = document.getElementById('improvementPlanSection');
    const improvementPlanContent = document.getElementById('improvementPlanContent');
    
    if (!improvementPlanSection || !improvementPlanContent) {
        console.error('개선 계획 섹션 요소를 찾을 수 없습니다.');
        return;
    }
    
    // 개선 계획은 항상 스트리밍으로 처리하므로 섹션만 준비
    improvementPlanContent.innerHTML = '';
    improvementPlanSection.style.display = 'block';
}

// API 연결 테스트
async function testApiConnection() {
    try {
        const response = await fetch('http://localhost:8000/', {
            method: 'GET'
        });
        console.log('API 서버 연결 테스트:', response.status, await response.json());
        return true;
    } catch (error) {
        console.error('API 서버 연결 실패:', error);
        return false;
    }
}

// 개선 계획 스트리밍 시작
async function startImprovementPlanStreaming() {
    const improvementPlanSection = document.getElementById('improvementPlanSection');
    const improvementPlanContent = document.getElementById('improvementPlanContent');
    
    if (!improvementPlanSection || !improvementPlanContent) {
        console.error('개선 계획 섹션 요소를 찾을 수 없습니다.');
        return;
    }
    
    // 스트리밍이 이미 진행 중이면 건너뛰기
    if (improvementPlanContent.querySelector('.streaming-plan-content')) {
        console.log('개선 계획 스트리밍이 이미 진행 중입니다.');
        return;
    }
    
    // 섹션 표시 및 초기화
    improvementPlanSection.style.display = 'block';
    improvementPlanContent.innerHTML = '';
    
    // 스트리밍 컨테이너 생성
    const streamingContainer = document.createElement('div');
    streamingContainer.className = 'plan-item-unified streaming-plan';
    
    const streamingContent = document.createElement('div');
    streamingContent.className = 'streaming-plan-content';
    streamingContent.textContent = '개선 계획을 생성하고 있습니다...';
    
    streamingContainer.appendChild(streamingContent);
    improvementPlanContent.appendChild(streamingContainer);
    
    try {
        console.log('개선 계획 스트리밍 API 호출 시작...');
        
        // API 연결 상태 확인
        const apiConnected = await testApiConnection();
        if (!apiConnected) {
            throw new Error('API 서버에 연결할 수 없습니다.');
        }
        
        // 개선 계획 스트리밍 API 호출
        const response = await fetch('http://localhost:8000/api/stream-improvement-plan', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                feedback_text: document.getElementById('feedbackContent')?.value || '',
                recipient_id: state.selectedRecipient || 'default_user',
                selected_tasks: state.selectedTasks
            })
        });

        console.log('API 응답 상태:', response.status, response.statusText);

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        // ReadableStream을 사용하여 스트리밍 처리
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        
        let buffer = '';
        
        // 스트리밍 시작 시 초기화
        streamingContent.textContent = '';
        streamingContent.classList.add('streaming');
        
        console.log('스트리밍 읽기 시작...');
        
        while (true) {
            const { done, value } = await reader.read();
            
            if (done) {
                console.log('스트리밍 완료');
                break;
            }
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop() || ''; // 마지막 불완전한 라인 보관
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));
                        console.log('스트리밍 메시지 수신:', data);
                        handleImprovementPlanStreamMessage(data, streamingContent);
                    } catch (e) {
                        console.error('스트리밍 메시지 파싱 실패:', e, 'Line:', line);
                    }
                }
            }
        }
        
    } catch (error) {
        console.error('개선 계획 스트리밍 오류:', error);
        
        // API 연결 실패 시 기본 개선 계획으로 폴백
        streamingContent.classList.remove('streaming');
        
        // 폴백 스트리밍 시뮬레이션
        console.log('폴백 스트리밍 시작...');
        const fallbackPlan = "1. 피드백의 구체성을 높여 실행 가능한 개선 방안을 제시합니다.\n2. 상대방의 입장을 고려한 건설적인 톤으로 수정합니다.\n3. 강점과 개선점의 균형을 맞춰 동기부여 효과를 높입니다.";
        
        // 폴백도 스트리밍 효과로 표시
        streamingContent.textContent = '';
        streamingContent.classList.add('streaming');
        
        const words = fallbackPlan.split(' ');
        for (let i = 0; i < words.length; i++) {
            await new Promise(resolve => setTimeout(resolve, 50));
            streamingContent.textContent += words[i] + (i < words.length - 1 ? ' ' : '');
        }
        
        streamingContent.classList.remove('streaming');
        convertTextToImprovementList(streamingContent);
        
        console.log('폴백 스트리밍 완료');
    }
}

// 개선 계획 스트리밍 메시지 처리 함수
function handleImprovementPlanStreamMessage(data, contentElement) {
    switch (data.type) {
        case 'status':
            // 상태 메시지 표시
            if (contentElement) {
                contentElement.textContent = data.message;
                contentElement.classList.add('streaming');
            }
            break;
            
        case 'token_stream':
            // 실시간 토큰 스트리밍 표시
            if (contentElement && data.token) {
                // 첫 토큰인 경우 초기화
                if (contentElement.textContent === '개선 계획을 생성하고 있습니다...' || 
                    contentElement.textContent.includes('분석을 시작합니다')) {
                    contentElement.textContent = '';
                    console.log('개선 계획 스트리밍 내용 초기화 완료');
                }
                
                // 토큰을 하나씩 추가
                contentElement.textContent += data.token;
                contentElement.classList.add('streaming');
                
                // 자동 스크롤
                contentElement.scrollTop = contentElement.scrollHeight;
                
            }
            break;
            
        case 'final_result':
            // 스트리밍 완료 후 최종 결과 정리
            if (contentElement) {
                console.log('개선 계획 final_result 처리 시작');
                
                // 최종 내용이 있다면 설정, 없다면 스트리밍된 내용 유지
                if (data.improvement_plan && 
                    (!contentElement.textContent || 
                     contentElement.textContent.includes('생성하고 있습니다') ||
                     contentElement.textContent.includes('분석을 시작합니다'))) {
                    contentElement.textContent = data.improvement_plan;
                }
                
                contentElement.classList.remove('streaming');
                
                // 부모 섹션이 보이도록 강제 표시
                const improvementSection = document.getElementById('improvementPlanSection');
                if (improvementSection) {
                    improvementSection.style.display = 'block';
                }
                
                // 텍스트를 리스트 형태로 변환
                convertTextToImprovementList(contentElement);
            }
            break;
            
        case 'complete':
            // 스트리밍 완료
            if (contentElement) {
                contentElement.classList.remove('streaming');
                
                // 텍스트를 리스트 형태로 변환 (완료 시점에서)
                convertTextToImprovementList(contentElement);
                
                // 텍스트가 비어있다면 폴백 표시
                if (!contentElement.textContent.trim()) {
                    displayFallbackImprovementPlan(contentElement);
                }
            }
            break;
            
        case 'error':
            // 오류 처리
            if (contentElement) {
                contentElement.classList.remove('streaming');
                displayFallbackImprovementPlan(contentElement);
            }
            console.error('개선 계획 스트리밍 오류:', data.message);
            break;
    }
}

// 텍스트를 개선 계획 리스트로 변환
function convertTextToImprovementList(contentElement) {
    if (!contentElement || !contentElement.parentElement) {
        console.warn('convertTextToImprovementList: contentElement is not in the DOM. Skipping conversion.');
        return;
    }

    const text = contentElement.textContent;
    const improvements = parseSummaryToImprovements(text);
    
    if (improvements.length > 0) {
        // 기존 컨테이너를 리스트로 변환
        const parentContainer = contentElement.parentElement;
        contentElement.remove();
        
        const list = document.createElement('ol');
        list.className = 'plan-list';
        
        improvements.forEach((improvement, index) => {
            const listItem = document.createElement('li');
            listItem.textContent = improvement;
            list.appendChild(listItem);
        });
        
        parentContainer.appendChild(list);
        console.log(`개선 계획 리스트 생성 완료 (${improvements.length}개 항목)`);
    } else {
        // 개선사항 파싱에 실패한 경우, 원본 텍스트를 그대로 표시
        if (text && text.length > 0) {
            contentElement.style.whiteSpace = 'pre-wrap';
            contentElement.style.fontSize = '14px';
            contentElement.style.lineHeight = '1.5';
            contentElement.style.color = '#212529';
            console.log('개선 계획을 원본 텍스트로 표시');
        }
    }
}

// 폴백 개선 계획 표시
function displayFallbackImprovementPlan(contentElement) {
    const fallbackPlan = [
        '피드백의 구체성을 높여 실행 가능한 개선 방안을 제시합니다.',
        '상대방의 입장을 고려한 건설적인 톤으로 수정합니다.',
        '강점과 개선점의 균형을 맞춰 동기부여 효과를 높입니다.'
    ];
    
    const parentContainer = contentElement.parentElement;
    contentElement.remove();
    
    const list = document.createElement('ol');
    list.className = 'plan-list';
    
    fallbackPlan.forEach(improvement => {
        const listItem = document.createElement('li');
        listItem.textContent = improvement;
        list.appendChild(listItem);
    });
    
    parentContainer.appendChild(list);
}

// 통합 스트리밍 메시지 처리 함수
async function handleUnifiedStreamMessage(data, existingOptimizationResult) {
    switch (data.type) {
        case 'status':
            // 상태 메시지 처리
            console.log('상태:', data.message);
            break;
            
        case 'scoring_result':
            // 스코어링 결과 처리
            state.feedbackScore = data.final_score;
            state.scoreAnalysisData = data.categories;
            state.isScoreAnalyzed = true;
            
            // 기존 최적화 결과 복원
            if (existingOptimizationResult) {
                state.optimizationResult = existingOptimizationResult;
            }
            
            // 카테고리 데이터 변환
            window.currentScoreCategories = data.categories.map(category => {
                console.log(`카테고리: ${category.category}, 세부점수:`, category.scores);
                return {
                    name: translateCategoryName(category.category),
                    score: category.total_score,
                    maxScore: 5,
                    color: getScoreColor(category.total_score),
                    detailScores: category.scores || []
                };
            });
            
            // UI 업데이트
            showScoreDataInTab();
            displayScoreResults(data.final_score);
            updateButtonStates();
            await showAnalysisAndRecommendations();
            break;
            
        case 'plan_start':
            // 개선 계획 스트리밍 시작
            console.log('개선 계획 스트리밍 시작:', data.message);
            startImprovementPlanDisplay();
            break;
            
        case 'token_stream':
            // 개선 계획 토큰 스트리밍
            if (data.token) {
                appendImprovementPlanToken(data.token);
            }
            break;
            
        case 'final_result':
            // 최종 결과 처리
            if (data.improvement_plan) {
                finalizeImprovementPlanDisplay(data.improvement_plan);
            }
            break;
            
        case 'complete':
            // 완료 처리
            console.log('통합 스트리밍 완료:', data.message);
            break;
            
        case 'error':
            // 에러 처리
            console.error('통합 스트리밍 에러:', data.message);
            setTotalScoreCalculating(false);
            showNotification(data.message || '오류가 발생했습니다.', 'error');
            break;
    }
}

// 개선 계획 표시 시작
function startImprovementPlanDisplay() {
    const improvementPlanSection = document.getElementById('improvementPlanSection');
    const improvementPlanContent = document.getElementById('improvementPlanContent');
    
    if (!improvementPlanSection || !improvementPlanContent) {
        console.error('개선 계획 섹션 요소를 찾을 수 없습니다.');
        return;
    }
    
    // 섹션 표시 및 초기화
    improvementPlanSection.style.display = 'block';
    improvementPlanContent.innerHTML = '';
    
    // 스트리밍 컨테이너 생성
    const streamingContainer = document.createElement('div');
    streamingContainer.className = 'plan-item-unified streaming-plan';
    streamingContainer.id = 'activeStreamingContainer';
    
    const streamingContent = document.createElement('div');
    streamingContent.className = 'streaming-plan-content';
    streamingContent.id = 'activeStreamingContent';
    streamingContent.classList.add('streaming');
    
    streamingContainer.appendChild(streamingContent);
    improvementPlanContent.appendChild(streamingContainer);
}

// 개선 계획 토큰 추가
function appendImprovementPlanToken(token) {
    const streamingContent = document.getElementById('activeStreamingContent');
    if (streamingContent) {
        streamingContent.textContent += token;
        streamingContent.scrollTop = streamingContent.scrollHeight;
    }
}

// 개선 계획 표시 완료
function finalizeImprovementPlanDisplay(improvementPlan) {
    const streamingContent = document.getElementById('activeStreamingContent');
    if (streamingContent) {
        streamingContent.classList.remove('streaming');
        
        // 최종 내용 설정 (스트리밍된 내용이 부족한 경우를 위해)
        if (!streamingContent.textContent.trim() && improvementPlan) {
            streamingContent.textContent = improvementPlan;
        }
        
        // 텍스트를 리스트 형태로 변환
        convertTextToImprovementList(streamingContent);
    }
}

// 기존 스코어링 결과에서 개선 계획 표시 (중복 API 호출 방지)
async function displayImprovementPlanFromResult(scoringResult) {
    const improvementPlanSection = document.getElementById('improvementPlanSection');
    const improvementPlanContent = document.getElementById('improvementPlanContent');
    
    if (!improvementPlanSection || !improvementPlanContent) {
        console.error('개선 계획 섹션 요소를 찾을 수 없습니다.');
        return;
    }
    
    // 섹션 표시 및 초기화
    improvementPlanSection.style.display = 'block';
    improvementPlanContent.innerHTML = '';
    
    // 스코어링 결과에서 개선 계획 추출
    const improvementPlan = scoringResult.summary || '';
    
    if (improvementPlan && improvementPlan.trim()) {
        console.log('기존 스코어링 결과에서 개선 계획 표시:', improvementPlan.substring(0, 100) + '...');
        
        // 개선 계획 컨테이너 생성
        const planContainer = document.createElement('div');
        planContainer.className = 'plan-item-unified';
        
        const planContent = document.createElement('div');
        planContent.className = 'plan-content';
        planContent.textContent = improvementPlan;
        
        planContainer.appendChild(planContent);
        improvementPlanContent.appendChild(planContainer);
        
        // 텍스트를 리스트 형태로 변환
        convertTextToImprovementList(planContent);
        
        console.log('기존 결과를 사용한 개선 계획 표시 완료');
    } else {
        console.log('스코어링 결과에 개선 계획이 없어 폴백 계획 표시');
        displayFallbackImprovementPlan(improvementPlanContent);
    }
}

// 점수 상세 진단 탭 닫기
function closeScoreAnalysisTab() {
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    const mainContainer = document.querySelector('.main-container');
    const optimizationTab = document.getElementById('feedbackOptimizationTab');
    
    if (scoreAnalysisTab && mainContainer) {
        // 탭에서 open 클래스 제거
        scoreAnalysisTab.classList.remove('open');
        
        // 다른 탭(피드백 최적화)이 열려있지 않으면 메인 컨테이너 축소
        if (!optimizationTab || !optimizationTab.classList.contains('open')) {
            mainContainer.classList.remove('expanded');
        }
        
        // 모든 추천 애니메이션 제거
        document.querySelectorAll('.tag.recommended').forEach(tag => {
            tag.classList.remove('recommended');
        });
        
        // 개선 계획 섹션 숨기기
        const improvementPlanSection = document.getElementById('improvementPlanSection');
        if (improvementPlanSection) {
            improvementPlanSection.style.display = 'none';
        }
    }
}

// 점수 차트 리셋
function resetScoreChart() {
    const scoreBars = document.querySelectorAll('.score-bar');
    
    scoreBars.forEach(bar => {
        bar.style.width = '0%';
    });
}

// AI 최적화 처리 - 스트리밍 버전
async function handleAiOptimize() {
    const feedbackContent = document.getElementById('feedbackContent');
    const originalContent = feedbackContent.value;

    if (!state.selectedRecipient) {
        showNotification('피드백 대상자를 먼저 선택해주세요.', 'error');
        return;
    }
    
    if (!originalContent.trim()) {
        showNotification('피드백 내용을 입력해주세요.', 'error');
        return;
    }

    if (!state.isScoreAnalyzed) {
        showNotification('먼저 피드백 점수를 확인해주세요.', 'warning');
        return;
    }

    // 이미 최적화 결과가 있는 경우 처리
    if (state.optimizationResult) {
        const optimizationTab = document.getElementById('feedbackOptimizationTab');
        
        // 탭이 열려있는 경우 그대로 유지
        if (optimizationTab && optimizationTab.classList.contains('open')) {
            showNotification('이미 최적화된 결과가 표시되고 있습니다.', 'info');
            return;
        }
        
        // 탭이 닫혀있는 경우 기존 결과로 다시 열기
        showOptimizationTab(state.optimizationResult, false);
        showNotification('기존 최적화 결과를 다시 표시합니다.', 'info');
        return;
    }

    // 최적화 시작 전 원본 피드백 내용 저장
    state.originalFeedbackBeforeOptimization = originalContent.trim();
    
    // 최적화 탭을 미리 열고 스트리밍 상태로 설정
    showOptimizationTab(null, true); // streaming=true
    
    try {
        // EventSource를 사용한 스트리밍 요청
        const response = await fetch('http://localhost:8000/api/stream-optimize-feedback', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                feedback_text: originalContent.trim(),
                recipient_id: state.selectedRecipient || 'default_user',
                selected_tasks: state.selectedTasks,
                selected_strengths: state.selectedStrengths,
                selected_improvements: state.selectedImprovements
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        // ReadableStream을 사용하여 스트리밍 처리
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        
        let buffer = '';
        
        while (true) {
            const { done, value } = await reader.read();
            
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop() || ''; // 마지막 불완전한 라인 보관
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));
                        handleStreamMessage(data);
                    } catch (e) {
                        console.error('Failed to parse stream message:', e);
                    }
                }
            }
        }
        
    } catch (error) {
        console.error('스트리밍 AI 최적화 오류:', error);
        
        // API 연결 실패 시 모의 최적화로 폴백
        console.warn('API 연결 실패, 모의 최적화로 폴백합니다.');
        const mockResult = {
            optimized_feedback: optimizeFeedbackContent(originalContent),
            summary: '1. 구체적인 개선 방향과 실행 가능한 방법을 더 명확히 제시해야 합니다.\n2. 상대방의 감정을 배려하며 건설적인 톤으로 수정이 필요합니다.\n3. 개선점과 함께 구체적인 해결 방법을 함께 제시해야 합니다.',
            original_score: state.feedbackScore || 15,
            optimized_score: (state.feedbackScore || 15) + 8
        };
        
        showOptimizationTab(mockResult, false);
    }
}

// 스트리밍 메시지 처리 함수
function handleStreamMessage(data) {
    console.log('스트리밍 메시지 수신:', data);
    
    const optimizedContent = document.getElementById('optimizedFeedbackContent');
    const streamingStatus = document.getElementById('streamingStatus');
    
    switch (data.type) {
        case 'status':
            // 스트리밍 상태는 유지하고 메시지만 업데이트 가능
            // optimizedContent는 건드리지 않음 (스트리밍 방해 방지)
            break;
            
        case 'original_score':
            state.originalScore = data.score;
            // 원본 점수는 이미 차트에 표시되어 있으므로 별도 업데이트 불필요
            break;
            
        case 'token_stream':
            if (optimizedContent) {
                // 첫 토큰이 올 때 placeholder 제거 및 dots 애니메이션 중지
                if (data.token && optimizedContent.querySelector('.streaming-placeholder')) {
                    stopDotsAnimation('dotsAnimation');
                    optimizedContent.textContent = '';
                    optimizedContent.classList.remove('loading'); // 중앙 정렬 해제
                    optimizedContent.classList.add('streaming');
                }
                // 토큰이 있으면 스트리밍 진행
                if (data.token) {
                    optimizedContent.textContent += data.token;
                    optimizedContent.classList.add('streaming');
                    optimizedContent.scrollTop = optimizedContent.scrollHeight;
                }
            }
            break;
            
        case 'final_result':
            if (streamingStatus) {
                streamingStatus.style.display = 'none';
            }
            // dots 애니메이션 중지
            stopDotsAnimation('dotsAnimation');
            if (optimizedContent) {
                // 스트리밍이 완료된 후 잠시 기다렸다가 하이라이트 적용
                setTimeout(() => {
                    applyDiffHighlightGradually(optimizedContent, data);
                }, 300); // 0.3초 후에 하이라이트 시작
                
                optimizedContent.classList.remove('streaming');
            }
            
            updateScoreVisualizer(data.original_score, data.optimized_score);
            
            state.optimizationResult = {
                optimized_feedback: data.optimized_feedback,
                original_score: data.original_score,
                optimized_score: data.optimized_score,
                comparison_result: data.comparison_result
            };
            break;
            
        case 'complete':
            if (streamingStatus) {
                streamingStatus.style.display = 'none';
            }
            if (optimizedContent) {
                optimizedContent.classList.remove('streaming');
            }
            // dots 애니메이션 중지
            stopDotsAnimation('dotsAnimation');
            // AI 최적화 완료 플래그 설정
            state.isOptimizationCompleted = true;
            console.log('AI 최적화 완료 - 원문 수정 감지 활성화');
            showNotification(data.message, 'success');
            break;
            
        case 'error':
            if (streamingStatus) {
                streamingStatus.style.display = 'none';
            }
            if (optimizedContent) {
                optimizedContent.classList.remove('streaming');
            }
            // dots 애니메이션 중지
            stopDotsAnimation('dotsAnimation');
            showNotification(data.message || '최적화 중 오류가 발생했습니다.', 'error');
            break;
    }
}

// 점수 차트를 원본 점수로 즉시 초기화
function initializeScoreChartWithScore(originalScore) {
    const visualizer = document.getElementById('scoreImprovementVisualizer');
    const valueElement = document.getElementById('scoreImprovementValue');
    const barBefore = document.getElementById('scoreBarBefore');
    const barAfter = document.getElementById('scoreBarAfter');
    const labelBefore = document.getElementById('scoreLabelBefore');
    const labelAfter = document.getElementById('scoreLabelAfter');

    if (!visualizer || !valueElement || !barBefore || !barAfter || !labelBefore || !labelAfter) {
        console.error('점수 시각화 요소를 찾을 수 없습니다.');
        return;
    }

    const maxScore = 30; // 최대 점수 30점
    const beforePercentage = (originalScore / maxScore) * 100;

    // 차트 즉시 표시
    visualizer.style.display = 'block';
    valueElement.textContent = `현재 점수: ${originalScore}점`;
    
    // 원본 점수 바 즉시 표시 (애니메이션 없이)
    barBefore.style.width = `${beforePercentage}%`;
    barAfter.style.width = '0%';
    
    labelBefore.textContent = `현재 ${originalScore}점`;
    labelAfter.textContent = '';
}


// 점수 시각화 업데이트 (개선 부분이 차오르는 애니메이션)
function updateScoreVisualizer(originalScore, optimizedScore) {
    const visualizer = document.getElementById('scoreImprovementVisualizer');
    const valueElement = document.getElementById('scoreImprovementValue');
    const barBefore = document.getElementById('scoreBarBefore');
    const barAfter = document.getElementById('scoreBarAfter');
    const labelBefore = document.getElementById('scoreLabelBefore');
    const labelAfter = document.getElementById('scoreLabelAfter');
    const scoreInfoText = document.getElementById('optimizationScoreInfo');

    if (!visualizer || !valueElement || !barBefore || !barAfter || !labelBefore || !labelAfter || !scoreInfoText) {
        console.error('점수 시각화 요소를 찾을 수 없습니다.');
        return;
    }

    const maxScore = 30; // 최대 점수 30점
    const improvementPercentage = ((optimizedScore - originalScore) / maxScore) * 100;
    const improvement = optimizedScore - originalScore;

    visualizer.style.display = 'block';
    scoreInfoText.style.display = 'none';

    // 점수 텍스트 업데이트
    valueElement.textContent = `${originalScore}점 → ${optimizedScore}점 (+${improvement}점)`;
    
    // 기존 점수 바는 그대로 두고, 개선 부분만 애니메이션으로 차오르게 함
    // barBefore는 이미 표시되어 있으므로 건드리지 않음
    
    // 개선 부분이 천천히 차오르는 애니메이션
    setTimeout(() => {
        barAfter.style.width = `${improvementPercentage}%`;
        barAfter.style.transition = 'width 1.5s ease-out';
    }, 300);

    labelBefore.textContent = `기존 ${originalScore}점`;
    labelAfter.textContent = `최적 ${optimizedScore}점`;
}


// 점 애니메이션 함수
let dotsAnimationInterval = null;
let scoreAnalysisDotsInterval = null;

function startDotsAnimation(elementId = 'dotsAnimation') {
    const dotsElement = document.getElementById(elementId);
    if (!dotsElement) return;
    
    let dotCount = 0;
    
    // 기존 애니메이션이 있다면 정리
    const intervalVar = elementId === 'scoreAnalysisDotsAnimation' ? 'scoreAnalysisDotsInterval' : 'dotsAnimationInterval';
    if (window[intervalVar]) {
        clearInterval(window[intervalVar]);
    }
    
    const interval = setInterval(() => {
        dotCount = (dotCount + 1) % 4;
        let dots = '';
        for (let i = 0; i < dotCount; i++) {
            dots += '.';
        }
        if (dotsElement) {
            dotsElement.textContent = dots;
        }
    }, 400);
    
    if (elementId === 'scoreAnalysisDotsAnimation') {
        scoreAnalysisDotsInterval = interval;
    } else {
        dotsAnimationInterval = interval;
    }
}

function stopDotsAnimation(elementId = 'dotsAnimation') {
    if (elementId === 'scoreAnalysisDotsAnimation') {
        if (scoreAnalysisDotsInterval) {
            clearInterval(scoreAnalysisDotsInterval);
            scoreAnalysisDotsInterval = null;
        }
    } else {
        if (dotsAnimationInterval) {
            clearInterval(dotsAnimationInterval);
            dotsAnimationInterval = null;
        }
    }
}

// 피드백 내용 최적화 (모의)
function optimizeFeedbackContent(content) {
    // 여기에 실제 AI 최적화 로직을 추가할 수 있습니다
    let optimized = content;
    
    if (state.aiOptimizationEnabled && state.selectedStrengths.length > 0) {
        optimized += `\n\n[AI 최적화] 특히 ${state.selectedStrengths.join(', ')} 부분에서 뛰어난 역량을 보여주셨습니다.`;
    }
    
    if (state.aiOptimizationEnabled && state.selectedImprovements.length > 0) {
        optimized += `\n앞으로 ${state.selectedImprovements.join(', ')} 역량을 더욱 발전시키시면 좋겠습니다.`;
    }
    
    return optimized;
}

// Summary 텍스트에서 개선 항목 추출 (번호가 매겨진 형태를 파싱)
function parseSummaryToImprovements(summaryText) {
    if (!summaryText || typeof summaryText !== 'string') {
        return [];
    }
    
    // 번호가 매겨진 항목들을 정규식으로 분리 (1., 2., 3. ... 형태)
    const numberedItems = summaryText.split(/\n?\d+\.\s*/).filter(item => item.trim().length > 0);
    
    // 각 항목을 정리하고 완전한 문장으로 만들기
    const improvements = numberedItems.map(item => {
        let cleanedItem = item.trim();
        
        // 불필요한 줄바꿈 제거하고 공백 정리
        cleanedItem = cleanedItem.replace(/\n/g, ' ').replace(/\s+/g, ' ');
        
        // 문장이 마침표로 끝나지 않으면 추가
        if (!cleanedItem.endsWith('.')) {
            cleanedItem += '.';
        }
        
        return cleanedItem;
    }).filter(item => item.length > 10); // 너무 짧은 항목 제거
    
    return improvements;
}

// 최적화 탭 표시 (스트리밍 지원)
function showOptimizationTab(result, streaming = false) {
    const optimizationTab = document.getElementById('feedbackOptimizationTab');
    const mainContainer = document.querySelector('.main-container');
    const optimizedContent = document.getElementById('optimizedFeedbackContent');
    const visualizer = document.getElementById('scoreImprovementVisualizer');
    const scoreInfoText = document.getElementById('optimizationScoreInfo');
    const streamingStatus = document.getElementById('streamingStatus');

    if (!optimizationTab || !mainContainer || !optimizedContent || !visualizer || !scoreInfoText) {
        console.error('최적화 탭 또는 관련 요소를 찾을 수 없습니다.');
        return;
    }

    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    if (scoreAnalysisTab && scoreAnalysisTab.classList.contains('open')) {
        scoreAnalysisTab.classList.remove('open');
    }

    // 차트를 처음부터 표시하고 초기 상태로 설정
    visualizer.style.display = 'block';
    scoreInfoText.style.display = 'none';

    if (streaming) {
        // 최적화된 피드백 내용 상자에 스트리밍 메시지 표시
        optimizedContent.innerHTML = '<span class="streaming-placeholder">더 좋은 피드백으로 업그레이드 중<span class="dots-animation" id="dotsAnimation"></span></span>';
        optimizedContent.classList.add('streaming', 'loading');
        
        // 점 애니메이션 시작
        startDotsAnimation('dotsAnimation');
        
        // 스트리밍 중 원본 점수로 차트 바로 표시
        const originalScore = state.feedbackScore || 20;
        initializeScoreChartWithScore(originalScore);
        
        // 기존 스트리밍 상태 메시지는 숨김
        if (streamingStatus) {
            streamingStatus.style.display = 'none';
        }
        
        optimizationTab.classList.add('open');
        mainContainer.classList.add('expanded');
        return;
    }

    if (result) {
        optimizedContent.textContent = result.optimized_feedback || result.optimized_content;
        const originalScore = result.original_score || state.feedbackScore || 20;
        const optimizedScore = result.optimized_score || originalScore + 4;
        updateScoreVisualizer(originalScore, optimizedScore);
        state.optimizationResult = result;
    }

    optimizationTab.classList.add('open');
    mainContainer.classList.add('expanded');
}

// 최적화 탭 닫기
function closeOptimizationTab() {
    const optimizationTab = document.getElementById('feedbackOptimizationTab');
    const mainContainer = document.querySelector('.main-container');
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    
    if (optimizationTab && mainContainer) {
        optimizationTab.classList.remove('open');
        
        if (!scoreAnalysisTab || !scoreAnalysisTab.classList.contains('open')) {
            mainContainer.classList.remove('expanded');
        }

        const visualizer = document.getElementById('scoreImprovementVisualizer');
        if (visualizer) {
            visualizer.style.display = 'none';
        }
        const scoreInfoText = document.getElementById('optimizationScoreInfo');
        if (scoreInfoText) {
            scoreInfoText.style.display = 'none';
            scoreInfoText.textContent = '피드백 총점이 4점 향상됩니다 (20 > 24점)';
        }
    }
}

// 점수 비교 탭 표시 (AI 최적화 후 카테고리별 점수 증가 시각화)
function showScoreComparisonTab(originalCategories, optimizedCategories, originalScore, optimizedScore) {
    console.log('showScoreComparisonTab 호출됨:', {
        originalCategories,
        optimizedCategories,
        originalScore,
        optimizedScore
    });
    
    const comparisonTab = document.getElementById('scoreComparisonTab');
    const mainContainer = document.querySelector('.main-container');
    
    console.log('DOM 요소 확인:', {
        comparisonTab: !!comparisonTab,
        mainContainer: !!mainContainer
    });
    
    if (!comparisonTab || !mainContainer) {
        console.error('점수 비교 탭 또는 메인 컨테이너를 찾을 수 없습니다.');
        return;
    }
    
    // 다른 탭들 닫기
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    const optimizationTab = document.getElementById('feedbackOptimizationTab');
    
    if (scoreAnalysisTab && scoreAnalysisTab.classList.contains('open')) {
        scoreAnalysisTab.classList.remove('open');
    }
    if (optimizationTab && optimizationTab.classList.contains('open')) {
        optimizationTab.classList.remove('open');
    }
    
    // 총점 정보 업데이트 (새로운 HTML 구조에 맞게)
    const scoreChangeDisplay = document.getElementById('scoreChangeDisplay');
    if (scoreChangeDisplay) {
        const diff = optimizedScore - originalScore;
        scoreChangeDisplay.innerHTML = `총점 <span class="score-before">${originalScore}</span> → <span class="score-after">${optimizedScore}</span> <span class="score-diff">(+${diff})</span>`;
    }
    
    // 카테고리별 비교 차트 생성
    populateCategoryComparisonChart(originalCategories, optimizedCategories);
    

    // 탭 열기
    console.log('탭 열기 시작');
    comparisonTab.classList.add('open');
    mainContainer.classList.add('expanded');
    console.log('탭 열기 완료 - 클래스 추가됨:', {
        comparisonTabHasOpen: comparisonTab.classList.contains('open'),
        mainContainerExpanded: mainContainer.classList.contains('expanded')
    });
}

// 카테고리별 비교 차트 생성
function populateCategoryComparisonChart(originalCategories, optimizedCategories) {
    const chartContainer = document.getElementById('categoryComparisonChart');
    if (!chartContainer) return;
    
    chartContainer.innerHTML = '';
    
    // 원본 카테고리 데이터를 기준으로 비교
    originalCategories.forEach((originalCategory, index) => {
        const optimizedCategory = optimizedCategories[index] || originalCategory;
        
        const categoryItem = document.createElement('div');
        categoryItem.className = 'category-comparison-item';
        
        const originalScore = originalCategory.score || 0;
        const optimizedScore = optimizedCategory.score || originalScore;
        const improvement = optimizedScore - originalScore;
        
        const MIN_PERCENTAGE = 2;
        const originalPercentage = originalScore === 0 ? MIN_PERCENTAGE : Math.max(MIN_PERCENTAGE, (originalScore / 5) * 100);
        const optimizedPercentage = optimizedScore === 0 ? MIN_PERCENTAGE : Math.max(MIN_PERCENTAGE, (optimizedScore / 5) * 100);
        
        categoryItem.innerHTML = `
            <div class="category-progress-comparison">
                <div class="category-progress-bar category-progress-before"></div>
                <div class="category-progress-bar category-progress-after"></div>
            </div>
            <div class="category-name-container">
                <span class="category-name">${originalCategory.name}</span>
            </div>
        `;
        
        chartContainer.appendChild(categoryItem);
        
        // 애니메이션 효과로 프로그레스 바 채우기
        setTimeout(() => {
            const beforeBar = categoryItem.querySelector('.category-progress-before');
            const afterBar = categoryItem.querySelector('.category-progress-after');
            
            if (beforeBar) {
                beforeBar.style.width = `${originalPercentage}%`;
            }

            if (afterBar) {

                
                // Animate width
                setTimeout(() => {
                    afterBar.style.width = `${optimizedPercentage}%`;
                }, 500);
            }
        }, 200 + index * 100); // 순차적 애니메이션
    });
}

// 점수 비교 탭 닫기
function closeScoreComparisonTab() {
    const comparisonTab = document.getElementById('scoreComparisonTab');
    const mainContainer = document.querySelector('.main-container');
    
    if (comparisonTab && mainContainer) {
        comparisonTab.classList.remove('open');
        mainContainer.classList.remove('expanded');
    }
}

// 점수 비교 탭 이벤트 설정
function setupScoreComparisonTab() {
    const closeComparisonBtn = document.getElementById('closeComparisonTabBtn');
    const applyComparisonBtn = document.getElementById('applyComparisonBtn');
    
    if (closeComparisonBtn) {
        closeComparisonBtn.addEventListener('click', closeScoreComparisonTab);
    }
    
    if (applyComparisonBtn) {
        applyComparisonBtn.addEventListener('click', applyOptimizedFeedbackFromComparison);
    }
}

// 비교 탭에서 최적화된 피드백 적용
function applyOptimizedFeedbackFromComparison() {
    if (!state.optimizationResult) {
        showNotification('최적화 결과가 없습니다.', 'error');
        return;
    }
    
    const feedbackContent = document.getElementById('feedbackContent');
    if (feedbackContent) {
        // 최적화된 피드백으로 텍스트 영역 업데이트
        feedbackContent.value = state.optimizationResult.optimized_feedback || state.optimizationResult.optimized_content;
        
        // 최적화 결과 정보 표시
        const originalScore = state.optimizationResult.original_score || state.feedbackScore || 0;
        const optimizedScore = state.optimizationResult.optimized_score || originalScore + 5;
        
        const improvementText = optimizedScore > originalScore ? 
            `점수가 ${originalScore}점에서 ${optimizedScore}점으로 향상되었습니다!` :
            '최적화가 완료되었습니다.';
            
        showNotification(`AI 최적화 완료! ${improvementText}`, 'success');
        
        // 상태 초기화 (재분석 필요)
        state.isScoreAnalyzed = false;
        const scoreBtn = document.getElementById('scoreBtn');
        const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');
        
        if (scoreBtn) {
            scoreBtn.classList.remove('analyzed', 'btn-secondary');
            scoreBtn.classList.add('btn-primary');
            scoreBtn.removeEventListener('click', openScoreAnalysisTab);
            scoreBtn.addEventListener('click', handleFeedbackScore);
            scoreBtn.textContent = '피드백 점수 확인';
        }
        
        if (aiOptimizeBtn) {
            aiOptimizeBtn.disabled = true;
        }
        
        // 점수 뱃지 숨기기
        const scoreBadge = document.getElementById('scoreBadge');
        if (scoreBadge) {
            scoreBadge.style.display = 'none';
        }
        
        // 모든 탭 닫기
        closeScoreComparisonTab();
        closeOptimizationTab();
        closeScoreAnalysisTab();
        
        // 전체 상태 완전 초기화
        resetAllApplicationStates();
        
        // UI 요소들 초기 상태로 리셋
        resetAllUIElements();
        
        console.log('최적화 피드백 적용 완료 - 모든 상태 및 UI 초기화');
    }
}

// 기존 최적화된 피드백 적용 함수 (기존 기능 유지)
function applyOptimizedFeedback() {
    console.log('applyOptimizedFeedback 호출됨');
    console.log('state.optimizationResult:', state.optimizationResult);
    console.log('window.currentScoreCategories:', window.currentScoreCategories);
    console.log('state.feedbackScore:', state.feedbackScore);
    console.log('state.isScoreAnalyzed:', state.isScoreAnalyzed);
    
    // 최적화 결과가 없는 경우 경고 표시하지만 계속 진행
    if (!state.optimizationResult) {
        console.warn('최적화 결과가 없습니다. 기본값으로 진행합니다.');
        // 기본값으로 최적화 결과 생성
        const originalScore = state.feedbackScore || 20;
        state.optimizationResult = {
            optimized_feedback: document.getElementById('feedbackContent')?.value || '',
            original_score: originalScore,
            optimized_score: originalScore + 4,
            comparison_result: null
        };
    }
    
    // 점수 분석이 안된 경우 기본 카테고리 생성
    let originalCategories = window.currentScoreCategories || [];
    if (originalCategories.length === 0) {
        console.warn('카테고리 데이터가 없습니다. 기본 카테고리를 생성합니다.');
        originalCategories = generateDefaultCategories();
        window.currentScoreCategories = originalCategories;
    }
    
    const optimizedCategories = generateOptimizedCategories(originalCategories);
    const originalScore = state.optimizationResult.original_score || state.feedbackScore || 20;
    const optimizedScore = state.optimizationResult.optimized_score || originalScore + 4;
    
    console.log('점수 비교 탭 표시 시작:', {
        originalCategories: originalCategories.length,
        optimizedCategories: optimizedCategories.length,
        originalScore,
        optimizedScore
    });
    
    showScoreComparisonTab(originalCategories, optimizedCategories, originalScore, optimizedScore);
}

// 기본 카테고리 데이터 생성
function generateDefaultCategories() {
    return [
        {
            name: "목표 및 결과 중심성",
            score: 2,
            maxScore: 5,
            color: '#fab005'
        },
        {
            name: "톤 앤 매너",
            score: 3,
            maxScore: 5,
            color: '#51cf66'
        },
        {
            name: "구체성과 명확성",
            score: 2,
            maxScore: 5,
            color: '#fab005'
        },
        {
            name: "명료성과 구조화",
            score: 3,
            maxScore: 5,
            color: '#51cf66'
        },
        {
            name: "수신자 맥락 반영",
            score: 2,
            maxScore: 5,
            color: '#fab005'
        },
        {
            name: "미래지향성과 실행 가능성",
            score: 2,
            maxScore: 5,
            color: '#fab005'
        }
    ];
}

// 최적화된 카테고리 데이터 생성 (모의)
function generateOptimizedCategories(originalCategories) {
    return originalCategories.map(category => {
        const improvementAmount = Math.floor(Math.random() * 2) + 1; // 1-2점 향상
        const newScore = Math.min(5, category.score + improvementAmount);
        
        return {
            ...category,
            score: newScore,
            color: newScore >= 3 ? '#51cf66' : newScore >= 2 ? '#fab005' : '#fa5252'
        };
    });
}

// 피드백 제출 처리
async function handleSubmitFeedback() {
    const feedbackContent = document.getElementById('feedbackContent').value;
    
    if (!state.selectedRecipient) {
        showNotification('피드백 대상자를 선택해주세요.', 'error');
        return;
    }
    
    if (!feedbackContent.trim()) {
        showNotification('피드백 내용을 입력해주세요.', 'error');
        return;
    }

    const feedbackData = {
        recipient: state.selectedRecipient,
        content: feedbackContent,
        strengths: state.selectedStrengths,
        improvements: state.selectedImprovements,
        selected_tasks: state.selectedTasks,
        ai_optimization_enabled: state.aiOptimizationEnabled,
        feedback_score: state.feedbackScore,
        created_at: new Date().toISOString()
    };

    showLoading(true);

    try {
        // Supabase에 저장 시도
        if (supabase) {
            const { data, error } = await supabase
                .from('feedback')
                .insert([feedbackData]);

            if (error) {
                throw error;
            }
            
            console.log('Supabase에 저장됨:', data);
            showNotification('피드백이 성공적으로 저장되었습니다! 🎉', 'success');
        } else {
            // 로컬 스토리지에 저장
            saveToLocalStorage(feedbackData);
            showNotification('피드백이 로컬에 저장되었습니다.', 'success');
        }

        // 폼 초기화
        setTimeout(() => {
            resetForm();
        }, 1500);

    } catch (error) {
        console.error('피드백 저장 오류:', error);
        
        // 오류 시 로컬 스토리지에 백업 저장
        try {
            saveToLocalStorage(feedbackData);
            showNotification('네트워크 오류로 로컬에 저장되었습니다.', 'warning');
        } catch (localError) {
            showNotification('저장 중 오류가 발생했습니다.', 'error');
        }
    } finally {
        showLoading(false);
    }
}

// 로컬 스토리지에 저장
function saveToLocalStorage(feedbackData) {
    const existingData = JSON.parse(localStorage.getItem('feedbackData') || '[]');
    existingData.push({
        ...feedbackData,
        id: Date.now() // 간단한 ID 생성
    });
    localStorage.setItem('feedbackData', JSON.stringify(existingData));
}

// 취소 처리
function handleCancel() {
    if (confirm('작성 중인 내용이 모두 사라집니다. 정말 취소하시겠습니까?')) {
        resetForm();
    }
}

// 피드백 점수 모달 표시
function showFeedbackScoreModal(score) {
    const modal = document.createElement('div');
    modal.className = 'score-modal';
    modal.innerHTML = `
        <div class="modal-overlay" onclick="this.parentElement.remove()">
            <div class="modal-content" onclick="event.stopPropagation()">
                <h3>피드백 점수</h3>
                <div class="score-display">
                    <div class="score-circle">
                        <span class="score-number">${score}</span>
                        <span class="score-text">점</span>
                    </div>
                    <div class="score-description">
                        ${getScoreDescription(score)}
                    </div>
                </div>
                <button class="btn-primary" onclick="this.closest('.score-modal').remove()">확인</button>
            </div>
        </div>
    `;
    
    modal.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        z-index: 9999;
    `;
    
    document.body.appendChild(modal);

    // 자동 제거
    setTimeout(() => {
        if (modal.parentElement) {
            modal.style.animation = 'slideOutToRight 0.3s ease-in forwards';
            setTimeout(() => modal.remove(), 300);
        }
    }, 5000);
}

// 점수 설명 반환
function getScoreDescription(score) {
    if (score >= 90) return '매우 우수한 피드백입니다! 🌟';
    if (score >= 80) return '좋은 피드백입니다! 👍';
    if (score >= 70) return '양호한 피드백입니다. 💡';
    if (score >= 60) return '보통 수준의 피드백입니다. 📝';
    return '개선이 필요한 피드백입니다. 🔧';
}

// CSS 애니메이션 추가
const style = document.createElement('style');
style.textContent = `
    @keyframes slideInFromRight {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    
    @keyframes slideOutToRight {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
    
    .notification-content {
        display: flex;
        align-items: center;
        gap: 12px;
    }
    
    .notification-close {
        background: none;
        border: none;
        color: white;
        font-size: 18px;
        cursor: pointer;
        margin-left: auto;
    }
    
    .loading-spinner {
        text-align: center;
        color: white;
    }
    
    .spinner {
        width: 40px;
        height: 40px;
        border: 4px solid rgba(255, 255, 255, 0.3);
        border-top: 4px solid white;
        border-radius: 50%;
        animation: spin 1s linear infinite;
        margin: 0 auto 16px;
    }
    
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
    
    .modal-overlay {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.5);
        display: flex;
        align-items: center;
        justify-content: center;
    }
    
    .modal-content {
        background: white;
        padding: 32px;
        border-radius: 16px;
        text-align: center;
        min-width: 300px;
    }
    
    .score-circle {
        width: 120px;
        height: 120px;
        border: 8px solid #228be6;
        border-radius: 50%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        margin: 20px auto;
    }
    
    .score-number {
        font-size: 36px;
        font-weight: 700;
        color: #228be6;
    }
    
    .score-text {
        font-size: 14px;
        color: #868e96;
    }
    
    .score-description {
        font-size: 16px;
        margin: 16px 0 24px;
        color: #212529;
    }
`;
document.head.appendChild(style);

// 추천 핵심가치 표시 함수
function showRecommendedValues(recommendedValues) {
    // 모든 태그에서 추천 클래스 제거
    document.querySelectorAll('.option-item.recommended').forEach(item => {
        item.classList.remove('recommended');
    });
    
    // 추천된 핵심가치에 반짝거리는 효과 추가
    recommendedValues.forEach(value => {
        // 강점 영역 체크
        const strengthOption = document.querySelector(`.strength-option input[value="${value}"]`);
        if (strengthOption) {
            const optionItem = strengthOption.closest('.option-item');
            if (optionItem && !optionItem.classList.contains('disabled')) {
                optionItem.classList.add('recommended');
            }
        }
        
        // 개선 영역 체크
        const improvementOption = document.querySelector(`.improvement-option input[value="${value}"]`);
        if (improvementOption) {
            const optionItem = improvementOption.closest('.option-item');
            if (optionItem && !optionItem.classList.contains('disabled')) {
                optionItem.classList.add('recommended');
            }
        }
    });
}

// 핵심가치 추천 로직 - 실제 AI API 호출
async function getSmartRecommendations() {
    const feedbackContent = document.getElementById('feedbackContent').value;
    
    if (!feedbackContent.trim() || feedbackContent.trim().length < 10) {
        // 피드백 내용이 충분하지 않은 경우 기본값 반환
        return {
            strengths: ['배려심'],
            improvements: ['리더십']
        };
    }
    
    try {
        console.log('AI 핵심가치 추천 API 호출 시작...');
        
        const response = await fetch('http://localhost:8000/api/recommend-core-values', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                feedback_text: feedbackContent.trim(),
                recipient_id: state.selectedRecipient || 'default_user',
                selected_tasks: state.selectedTasks
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const result = await response.json();
        
        console.log('AI 핵심가치 추천 결과:', result);
        
        return {
            strengths: result.strengths || ['배려심'],
            improvements: result.improvements || ['리더십']
        };
        
    } catch (error) {
        console.error('AI 핵심가치 추천 API 오류:', error);
        
        // API 실패 시 폴백 로직 (기존 하드코딩된 로직)
        return getSmartRecommendationsFallback(feedbackContent);
    }
}

// Diff 결과를 HTML로 변환하여 insert된 부분만 하이라이트 표시
function renderDiffHighlight(comparisonResult) {
    if (!comparisonResult || comparisonResult.length === 0) {
        return '';
    }
    
    let html = '';
    
    comparisonResult.forEach((diff) => {
        const operation = diff.operation;
        const value = diff.value;
        
        if (!value) return; // 빈 값은 스킵
        
        switch (operation) {
            case 'equal':
                // 변경되지 않은 텍스트 (일반 텍스트로 표시)
                html += escapeHtml(value);
                break;
            case 'insert':
                // 추가된 텍스트만 하이라이트 (초록색 배경)
                html += `<span class="diff-highlight inserted" data-operation="개선된 내용">${escapeHtml(value)}</span>`;
                break;
            case 'delete':
                // 삭제된 텍스트는 표시하지 않음 (건너뛰기)
                break;
            default:
                // 알 수 없는 operation은 일반 텍스트로 처리
                html += escapeHtml(value);
        }
    });
    
    return html;
}

// HTML 이스케이프 함수
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// 폴백 추천 로직 (API 실패 시 사용)
function getSmartRecommendationsFallback(feedbackContent) {
    const content = feedbackContent.toLowerCase();
    const strengths = [];
    const improvements = [];
    
    // 피드백 내용 분석 기반 추천
    if (content.includes('협업') || content.includes('팀') || content.includes('함께')) {
        strengths.push('협동');
    }
    
    if (content.includes('리드') || content.includes('이끌') || content.includes('주도')) {
        strengths.push('리더십');
    }
    
    if (content.includes('배려') || content.includes('도움') || content.includes('친절')) {
        strengths.push('배려심');
    }
    
    if (content.includes('도전') || content.includes('새로운') || content.includes('시도')) {
        strengths.push('도전');
    }
    
    // 개선점 추천 로직 (부족하거나 향상이 필요한 부분)
    if (content.includes('부족') || content.includes('개선') || content.includes('향상')) {
        if (content.includes('소통') || content.includes('의사표현')) {
            improvements.push('협동');
        }
        if (content.includes('주도성') || content.includes('적극성')) {
            improvements.push('리더십');
        }
    }
    
    // 기본 추천값 (분석 내용이 없는 경우)
    if (strengths.length === 0) {
        strengths.push('배려심');
    }
    if (improvements.length === 0) {
        improvements.push('리더십');
    }
    
    return {
        strengths: strengths.slice(0, 2), // 최대 2개
        improvements: improvements.slice(0, 2) // 최대 2개
    };
}

// 사용자별 업무내역 로드
async function loadUserTasks() {
    const tasksContent = document.getElementById('tasksContent');
    const tasksLoading = tasksContent.querySelector('.tasks-loading');
    const noTasks = tasksContent.querySelector('.no-tasks');
    
    if (!state.selectedRecipient) {
        // 대상자가 선택되지 않은 경우 빈 상태 표시
        clearTasksContent();
        noTasks.style.display = 'block';
        return;
    }
    
    // 로딩 상태 표시
    clearTasksContent();
    tasksLoading.style.display = 'block';
    
    try {
        console.log('업무내역 로드 시작:', state.selectedRecipient);
        
        // API 연결 상태 확인
        const response = await fetch(`http://localhost:8000/api/user-tasks/${state.selectedRecipient}`, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json',
            }
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const result = await response.json();
        console.log('업무내역 로드 결과:', result);
        
        // 로딩 상태 숨기기
        tasksLoading.style.display = 'none';
        
        if (result.projects && Object.keys(result.projects).length > 0) {
            renderUserTasks(result.projects);
        } else {
            noTasks.style.display = 'block';
        }
        
    } catch (error) {
        console.error('업무내역 로드 오류:', error);
        
        // API 연결 실패 시 모의 데이터로 폴백
        console.warn('API 연결 실패, 로컬 모의 데이터를 사용합니다.');
        tasksLoading.style.display = 'none';
        
        // 로컬 모의 데이터 생성
        const mockProjects = generateMockProjects();
        if (mockProjects && Object.keys(mockProjects).length > 0) {
            renderUserTasks(mockProjects);
        } else {
            noTasks.style.display = 'block';
        }
    }
}

// 업무내역 콘텐츠 초기화
function clearTasksContent() {
    const tasksContent = document.getElementById('tasksContent');
    const dynamicElements = tasksContent.querySelectorAll('.project-section, .divider');
    dynamicElements.forEach(element => element.remove());
    
    // 로딩과 빈 상태 메시지 숨기기
    const tasksLoading = tasksContent.querySelector('.tasks-loading');
    const noTasks = tasksContent.querySelector('.no-tasks');
    if (tasksLoading) tasksLoading.style.display = 'none';
    if (noTasks) noTasks.style.display = 'none';
}

// 사용자 업무내역 렌더링
function renderUserTasks(projects) {
    const tasksContent = document.getElementById('tasksContent');
    
    const projectNames = Object.keys(projects);
    projectNames.forEach((projectName, projectIndex) => {
        const tasks = projects[projectName];
        
        // 프로젝트 섹션 생성
        const projectSection = document.createElement('div');
        projectSection.className = 'project-section';
        
        // 프로젝트 헤더
        const projectHeader = document.createElement('div');
        projectHeader.className = 'project-header';
        
        const projectTitle = document.createElement('span');
        projectTitle.className = 'project-title';
        projectTitle.textContent = projectName;
        
        projectHeader.appendChild(projectTitle);
        projectSection.appendChild(projectHeader);
        
        // 태스크 아이템들 생성
        tasks.forEach(task => {
            const taskItem = createTaskElement(task);
            projectSection.appendChild(taskItem);
        });
        
        tasksContent.appendChild(projectSection);
        
        // 마지막 프로젝트가 아닌 경우 구분선 추가
        if (projectIndex < projectNames.length - 1) {
            const divider = document.createElement('div');
            divider.className = 'divider';
            tasksContent.appendChild(divider);
        }
    });
    
    console.log(`업무내역 렌더링 완료: ${projectNames.length}개 프로젝트`);
}

// 태스크 요소 생성
function createTaskElement(task) {
    const taskItem = document.createElement('div');
    taskItem.className = 'task-item';
    
    // 완료된 태스크인 경우 클래스 추가
    if (task.todo_state === 'done') {
        taskItem.classList.add('completed');
    }
    
    // 체크박스 라벨
    const checkbox = document.createElement('label');
    checkbox.className = 'task-checkbox';
    
    const input = document.createElement('input');
    input.type = 'checkbox';
    if (task.todo_state === 'done') {
        input.checked = true;
    }
    
    const checkmark = document.createElement('span');
    checkmark.className = 'checkmark';
    
    checkbox.appendChild(input);
    checkbox.appendChild(checkmark);
    
    // 태스크 라벨
    const taskLabel = document.createElement('span');
    taskLabel.className = 'task-label';
    taskLabel.textContent = task.todo_title || '제목 없음';
    
    // 액션 버튼
    const taskAction = document.createElement('button');
    taskAction.className = 'task-action';
    taskAction.setAttribute('data-action', 'add');
    taskAction.textContent = '+';
    
    taskItem.appendChild(checkbox);
    taskItem.appendChild(taskLabel);
    taskItem.appendChild(taskAction);
    
    return taskItem;
}

// 모의 프로젝트 데이터 생성 (폴백용)
function generateMockProjects() {
    if (!state.selectedRecipient) return {};
    
    // 간단한 모의 데이터
    return {
        "피드백 스코어링&피드백 최적화": [
            {
                "todo_title": "모델 성능 비교 완료",
                "todo_state": "done",
                "priority": "high"
            },
            {
                "todo_title": "프롬프트 최적화 작업",
                "todo_state": "progress",
                "priority": "high"
            },
            {
                "todo_title": "AI 최적화 기능 개선",
                "todo_state": "progress",
                "priority": "medium"
            }
        ]
    };
}

// 태그 클릭 시 추천 효과 제거
function handleTagClick(event) {
    const tag = event.target;
    if (tag.classList.contains('recommended')) {
        tag.classList.remove('recommended');
    }
}

// 추천 핵심가치 데모 실행 함수 (테스트용)
function demoRecommendedValues() {
    const recommended = getRecommendedValues();
    showRecommendedValues(recommended);
    console.log('추천된 핵심가치:', recommended);
}

// 전역 함수로 노출 (테스트용)
window.showRecommendedValues = showRecommendedValues;
window.demoRecommendedValues = demoRecommendedValues;

// 디버깅용 함수들
window.debugRecommendation = function() {
    console.log('=== 추천 시스템 디버깅 ===');
    console.log('현재 상태:', {
        hasFeedbackContent: state.hasFeedbackContent,
        hasSelectedTasks: state.hasSelectedTasks,
        isRecommendationShown: state.isRecommendationShown,
        recommendationTimer: !!state.recommendationTimer
    });
    
    const feedbackContent = document.getElementById('feedbackContent').value;
    console.log('피드백 내용:', feedbackContent);
    console.log('선택된 태스크:', state.selectedTasks);
    
    // 강제 추천 표시
    console.log('강제 추천 시작...');
    showAiRecommendations();
};

window.forceStartTimer = function() {
    console.log('강제 타이머 시작...');
    state.hasFeedbackContent = true;
    state.isRecommendationShown = false;
    startRecommendationTimer();
}; 

// 추천 핵심가치 가져오기
function getRecommendedValues(analysisData) {
    // 분석 데이터를 기반으로 추천 핵심가치 결정
    const recommendations = {
        strengths: ['협동'],
        improvements: ['리더십']
    };
    
    return recommendations;
}

// 폼 초기화
function resetForm() {
    // 폼 필드 초기화
    document.getElementById('recipientSelect').value = '';
    document.getElementById('feedbackContent').value = '';
    document.getElementById('aiToggle').checked = false;

    // 상태 초기화
    state.selectedRecipient = '';
    state.selectedStrengths = [];
    state.selectedImprovements = [];
    state.selectedTasks = [];
    state.aiOptimizationEnabled = false;
    state.feedbackScore = null;
    state.scoreAnalysisData = null;
    state.lastScoringResponse = null;
    state.isScoreAnalyzed = false;
    
    // 최적화 상태 초기화
    state.isOptimizationCompleted = false;
    state.originalFeedbackBeforeOptimization = '';
    state.optimizationResult = null;
    hideOptimizationNotice();

    // 모든 체크박스 초기화
    const allCheckboxes = document.querySelectorAll('input[name="strength"], input[name="improvement"]');
    allCheckboxes.forEach(checkbox => {
        checkbox.checked = false;
        const optionItem = checkbox.closest('.option-item');
        if (optionItem) {
            optionItem.classList.remove('disabled', 'selected', 'recommended');
        }
        checkbox.disabled = false;
    });

    // 태스크 선택 해제
    document.querySelectorAll('.task-item').forEach(item => {
        item.classList.remove('selected');
        const action = item.querySelector('.task-action');
        if (action) {
            action.setAttribute('data-action', 'add');
            action.textContent = '+';
            action.style.color = '#868e96';
        }
    });

    updateTaskPanelTitle();

    // UI 요소 초기화
    const scoreBadge = document.getElementById('scoreBadge');
    const analysisResult = document.getElementById('analysisResult');
    const scoreBtn = document.getElementById('scoreBtn');
    const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');
    
    if (scoreBadge) scoreBadge.style.display = 'none';
    if (analysisResult) analysisResult.style.display = 'none';
    
    if (scoreBtn) {
        scoreBtn.classList.remove('analyzed');
        scoreBtn.classList.remove('btn-secondary');
        scoreBtn.classList.add('btn-outline');
        scoreBtn.removeEventListener('click', openScoreAnalysisTab);
        scoreBtn.addEventListener('click', handleFeedbackScore);
    }
    
    if (aiOptimizeBtn) {
        aiOptimizeBtn.disabled = true;
    }
    
    // 분석 결과 텍스트 숨김
    hideAnalysisResults();
    
    // 점수 상세 진단 탭 닫기 (클래스 제거로 처리)
    closeScoreAnalysisTab();
}

// 피드백 히스토리 로드
async function loadFeedbackHistory() {
    try {
        if (supabase) {
            const { data, error } = await supabase
                .from('feedback')
                .select('*')
                .order('created_at', { ascending: false })
                .limit(5);

            if (error) {
                console.error('Supabase 로드 오류:', error);
                return;
            }

            console.log('최근 피드백:', data);
        }
    } catch (error) {
        console.error('피드백 히스토리 로드 오류:', error);
    }
}

// 알림 표시
function showNotification(message, type = 'info') {
    // 기존 알림 제거
    const existingNotification = document.querySelector('.notification');
    if (existingNotification) {
        existingNotification.remove();
    }

    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <div class="notification-content">
            <span class="notification-icon">${getNotificationIcon(type)}</span>
            <span class="notification-message">${message}</span>
            <button class="notification-close" onclick="this.parentElement.parentElement.remove()">×</button>
        </div>
    `;

    // 스타일 추가
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 1000;
        background: ${getNotificationColor(type)};
        color: white;
        padding: 16px 20px;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        animation: slideInFromRight 0.3s ease-out;
        max-width: 400px;
    `;

    document.body.appendChild(notification);

    // 자동 제거
    setTimeout(() => {
        if (notification.parentElement) {
            notification.style.animation = 'slideOutToRight 0.3s ease-in forwards';
            setTimeout(() => notification.remove(), 300);
        }
    }, 5000);
}

// 알림 아이콘 반환
function getNotificationIcon(type) {
    switch (type) {
        case 'success': return '✅';
        case 'error': return '❌';
        case 'warning': return '⚠️';
        default: return 'ℹ️';
    }
}

// 알림 색상 반환
function getNotificationColor(type) {
    switch (type) {
        case 'success': return '#28a745';
        case 'error': return '#dc3545';
        case 'warning': return '#ffc107';
        default: return '#17a2b8';
    }
}

// 피드백 내용 입력 변화 감지
function handleFeedbackContentChange(e) {
    const content = e.target.value;
    const trimmedContent = content.trim();
    state.hasFeedbackContent = trimmedContent.length > 0;
    
    // 활동 시간 업데이트
    state.lastActivityTime = Date.now();
    
    // AI 최적화 완료 후 원문 수정 시 알림 표시
    if (state.isOptimizationCompleted && state.originalFeedbackBeforeOptimization) {
        // 최적화 전 원본과 현재 내용이 다른 경우 알림 표시
        if (trimmedContent !== state.originalFeedbackBeforeOptimization.trim()) {
            showOptimizationNotice();
        } else {
            hideOptimizationNotice();
        }
    }
    
    // 피드백 내용이 실제로 의미있게 변경되었을 때만 추천 숨기기
    // (단순 공백 추가/제거나 한 글자 변경은 무시)
    const contentChanged = Math.abs(trimmedContent.length - state.lastFeedbackContent.length) > 5 || 
                          (trimmedContent !== state.lastFeedbackContent && trimmedContent.length > 10);
    
    if (contentChanged && state.isRecommendationShown) {
        hideRecommendations();
        state.lastFeedbackContent = trimmedContent;
    }
    
    // 추천 조건 확인
    checkRecommendationConditions();
    
    // 타이핑 중에는 타이머를 리셋하지 않음 (blur 시에만 타이머 시작)
}

// 추천 타이머 리셋 (타이머만 취소, 추천은 유지)
// 텍스트 수정이나 태스크 변경 시에만 호출되어야 함
function resetRecommendationTimer() {
    if (state.recommendationTimer) {
        console.log('기존 타이머 취소');
        clearTimeout(state.recommendationTimer);
        state.recommendationTimer = null;
    }
    
    // 추천이 표시되어 있을 때는 타이머만 제거하고 추천은 유지
    // (피드백 내용이나 업무 변경시에만 hideRecommendations 호출)
}

// 추천 타이머 시작
function startRecommendationTimer() {
    // 조건이 만족되는 경우에만 타이머 시작
    console.log('startRecommendationTimer 호출:', {
        hasFeedbackContent: state.hasFeedbackContent,
        hasSelectedTasks: state.hasSelectedTasks,
        isRecommendationShown: state.isRecommendationShown
    });
    
    if (state.hasFeedbackContent && !state.isRecommendationShown) {
        console.log('3초 타이머 시작!');
        state.recommendationTimer = setTimeout(async () => {
            console.log('타이머 완료 - AI 추천 표시');
            await showAiRecommendations();
        }, 3000); // 3초 후 추천 표시
    } else {
        console.log('타이머 시작 조건 불만족:', {
            hasFeedbackContent: state.hasFeedbackContent,
            isRecommendationShown: state.isRecommendationShown
        });
    }
}

// 전역 활동 감지 설정
function setupActivityDetection() {
    // 클릭 감지만 (마우스 움직임이나 호버는 제외)
    document.addEventListener('click', () => {
        state.lastActivityTime = Date.now();
        // 단순 클릭으로는 타이머를 리셋하지 않음
        // 텍스트 수정이나 태스크 변경 시에만 타이머 리셋
        // (handleFeedbackContentChange와 handleTaskCheckboxChange에서 처리)
    });
    
    // 키보드 입력 감지 (실제 타이핑 활동)
    document.addEventListener('keydown', () => {
        state.lastActivityTime = Date.now();
        // 추천이 표시된 상태에서는 단순 키보드 입력으로 추천을 숨기지 않음
        // 타이머만 리셋
        resetRecommendationTimer();
    });
}

// 추천 조건 확인
function checkRecommendationConditions() {
    const shouldShowRecommendation = state.hasFeedbackContent; // 태스크 선택 조건 제거
    
    console.log('추천 조건 확인:', {
        hasFeedbackContent: state.hasFeedbackContent,
        hasSelectedTasks: state.hasSelectedTasks,
        shouldShowRecommendation: shouldShowRecommendation,
        isRecommendationShown: state.isRecommendationShown
    });
    
    if (shouldShowRecommendation && !state.isRecommendationShown) {
        // 조건이 만족되고 타이머가 없을 때만 새 타이머 시작
        if (!state.recommendationTimer) {
            console.log('추천 타이머 시작 중...');
            startRecommendationTimer();
        } else {
            console.log('타이머가 이미 실행 중임');
        }
    } else if (!shouldShowRecommendation && state.isRecommendationShown) {
        // 조건이 만족되지 않으면 추천 숨기기
        console.log('추천 조건 불만족으로 추천 숨김');
        hideRecommendations();
    }
}

// AI 추천 표시
async function showAiRecommendations() {
    if (state.isRecommendationShown) return;
    
    console.log('AI 추천 표시 시작');
    
    // 추천할 핵심가치 결정 (실제 AI API 호출)
    const recommendations = await getSmartRecommendations();
    
    // 강점 영역 추천 표시
    if (recommendations.strengths && recommendations.strengths.length > 0) {
        recommendations.strengths.forEach(value => {
            const strengthOption = document.querySelector(`.strength-option input[value="${value}"]`);
            // 선택 여부와 관계없이 추천 표시 (disabled만 체크)
            if (strengthOption && !strengthOption.disabled) {
                const optionItem = strengthOption.closest('.option-item');
                if (optionItem) {
                    optionItem.classList.add('recommended');
                }
            }
        });
        
        // 강점 분석 텍스트 표시
        const strengthText = document.getElementById('strengthAnalysisText');
        if (strengthText) {
            strengthText.textContent = `핵심가치 분석 결과, ${recommendations.strengths.join(', ')}이(가) 돋보입니다.`;
            strengthText.classList.add('show');
        }
    }
    
    // 개선 영역 추천 표시
    if (recommendations.improvements && recommendations.improvements.length > 0) {
        recommendations.improvements.forEach(value => {
            const improvementOption = document.querySelector(`.improvement-option input[value="${value}"]`);
            // 선택 여부와 관계없이 추천 표시 (disabled만 체크)
            if (improvementOption && !improvementOption.disabled) {
                const optionItem = improvementOption.closest('.option-item');
                if (optionItem) {
                    optionItem.classList.add('recommended');
                }
            }
        });
        
        // 개선 분석 텍스트 표시
        const improvementText = document.getElementById('improvementAnalysisText');
        if (improvementText) {
            improvementText.textContent = `핵심가치 분석 결과, ${recommendations.improvements.join(', ')}을(를) 개선할 수 있습니다.`;
            improvementText.classList.add('show');
        }
    }
    
    state.isRecommendationShown = true;
    
    // 현재 피드백 내용 저장 (추천 기준점으로 사용)
    const feedbackContent = document.getElementById('feedbackContent');
    if (feedbackContent) {
        state.lastFeedbackContent = feedbackContent.value.trim();
    }
    
    // 알림 표시
    showNotification('AI가 핵심가치를 추천하고 있습니다! 반짝이는 버튼을 확인해보세요.', 'info');
}

// 추천 숨기기
function hideRecommendations() {
    // 모든 추천 클래스 제거
    document.querySelectorAll('.option-item.recommended').forEach(item => {
        item.classList.remove('recommended');
    });
    
    // 분석 텍스트 숨기기
    const strengthText = document.getElementById('strengthAnalysisText');
    const improvementText = document.getElementById('improvementAnalysisText');
    
    if (strengthText) strengthText.classList.remove('show');
    if (improvementText) improvementText.classList.remove('show');
    
    state.isRecommendationShown = false;
    
    // 타이머 제거
    if (state.recommendationTimer) {
        clearTimeout(state.recommendationTimer);
        state.recommendationTimer = null;
    }
}

// 분석 결과 숨기기 함수 추가
function hideAnalysisResults() {
    const strengthText = document.getElementById('strengthAnalysisText');
    const improvementText = document.getElementById('improvementAnalysisText');
    
    if (strengthText) strengthText.classList.remove('show');
    if (improvementText) improvementText.classList.remove('show');
}

// 최적화 알림 표시
function showOptimizationNotice() {
    const noticeElement = document.querySelector('.optimization-notice');
    if (noticeElement) {
        noticeElement.style.display = 'block';
        noticeElement.style.visibility = 'visible';
        noticeElement.style.opacity = '1';
        console.log('최적화 알림 표시됨: 원문 수정 감지');
    }
}

// 최적화 알림 숨기기
function hideOptimizationNotice() {
    const noticeElement = document.querySelector('.optimization-notice');
    if (noticeElement) {
        noticeElement.style.display = 'none';
        noticeElement.style.visibility = 'hidden';
        noticeElement.style.opacity = '0';
        console.log('최적화 알림 숨김: 원문으로 복원됨');
    }
}

// 로딩 표시
function showLoading(show = true) {
    let loader = document.querySelector('.loading-overlay');
    
    if (show && !loader) {
        loader = document.createElement('div');
        loader.className = 'loading-overlay';
        loader.innerHTML = `
            <div class="loading-spinner">
                <div class="spinner"></div>
                <p>처리 중...</p>
            </div>
        `;
        
        loader.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.5);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 9999;
        `;
        
        document.body.appendChild(loader);
    } else if (!show && loader) {
        loader.remove();
    }
}

// 전체 애플리케이션 상태 초기화 함수
function resetAllApplicationStates() {
    // 상태 객체 초기화 (selectedRecipient는 유지)
    // state.selectedRecipient = ''; // 수신자는 유지
    state.selectedStrengths = [];
    state.selectedImprovements = [];
    state.selectedTasks = [];
    state.aiOptimizationEnabled = false;
    state.feedbackScore = null;
    state.scoreAnalysisData = null;
    state.isScoreAnalyzed = false;
    state.hasFeedbackContent = false;
    state.hasSelectedTasks = false;
    state.isRecommendationShown = false;
    state.optimizationResult = null;
    state.isOptimizationCompleted = false;
    state.originalFeedbackBeforeOptimization = '';
    
    // 추천 타이머 정리
    if (state.recommendationTimer) {
        clearTimeout(state.recommendationTimer);
        state.recommendationTimer = null;
    }
    
    // 전역 변수들 초기화
    window.currentScoreCategories = [];
    
    console.log('모든 애플리케이션 상태가 초기화되었습니다.');
}

// 모든 UI 요소들 초기 상태로 리셋
function resetAllUIElements() {
    // 피드백 대상자는 유지 (최적화된 피드백이 해당 수신자에게 맞춰져 있으므로)
    // const recipientSelect = document.getElementById('recipientSelect');
    // if (recipientSelect) {
    //     recipientSelect.value = '';
    // }
    
    // 핵심가치 선택 초기화
    const strengthOptions = document.querySelectorAll('input[name="strength"]');
    const improvementOptions = document.querySelectorAll('input[name="improvement"]');
    
    strengthOptions.forEach(option => option.checked = false);
    improvementOptions.forEach(option => option.checked = false);
    
    // AI 분석 텍스트 숨기기
    const strengthAnalysisText = document.getElementById('strengthAnalysisText');
    const improvementAnalysisText = document.getElementById('improvementAnalysisText');
    if (strengthAnalysisText) strengthAnalysisText.style.display = 'none';
    if (improvementAnalysisText) improvementAnalysisText.style.display = 'none';
    
    // 업무내역 선택 초기화
    const taskCheckboxes = document.querySelectorAll('.task-item input[type="checkbox"]');
    taskCheckboxes.forEach(checkbox => checkbox.checked = false);
    
    // 버튼 상태 초기화
    const scoreBtn = document.getElementById('scoreBtn');
    const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');
    
    if (scoreBtn) {
        scoreBtn.classList.remove('analyzed', 'btn-secondary');
        scoreBtn.classList.add('btn-primary');
        scoreBtn.textContent = '피드백 점수 확인';
        scoreBtn.removeEventListener('click', openScoreAnalysisTab);
        scoreBtn.addEventListener('click', handleFeedbackScore);
    }
    
    if (aiOptimizeBtn) {
        aiOptimizeBtn.disabled = true;
        aiOptimizeBtn.classList.remove('btn-primary');
        aiOptimizeBtn.classList.add('btn-secondary');
    }
    
    // 점수 뱃지 숨기기
    const scoreBadge = document.getElementById('scoreBadge');
    if (scoreBadge) {
        scoreBadge.style.display = 'none';
    }
    
    // 컨테이너 확장 상태 해제
    const mainContainer = document.querySelector('.main-container');
    if (mainContainer) {
        mainContainer.classList.remove('expanded');
    }
    
    // 애니메이션 정리
    stopDotsAnimation('dotsAnimation');
    stopDotsAnimation('scoreAnalysisDotsAnimation');
    
    // 점수 차트 완전히 지우기
    const scoreChart = document.getElementById('scoreChart');
    if (scoreChart) {
        scoreChart.innerHTML = '';
    }
    
    // 개선 계획 섹션 숨기기 및 내용 지우기
    const improvementPlanSection = document.getElementById('improvementPlanSection');
    const improvementPlanContent = document.getElementById('improvementPlanContent');
    if (improvementPlanSection) {
        improvementPlanSection.style.display = 'none';
    }
    if (improvementPlanContent) {
        improvementPlanContent.innerHTML = '';
    }
    
    // 총점 표시 초기화
    const totalScoreDisplay = document.getElementById('totalScoreDisplay');
    if (totalScoreDisplay) {
        totalScoreDisplay.textContent = '총점: -점';
    }
    
    // 최적화 관련 알림 숨기기
    hideOptimizationNotice();
    
    console.log('모든 UI 요소가 초기 상태로 리셋되었습니다.');
}


// 점진적으로 diff 하이라이트 적용
function applyDiffHighlightGradually(container, data) {
    // Diff 결과가 있으면 하이라이트로 표시, 없으면 일반 텍스트로 표시
    if (data.comparison_result && data.comparison_result.length > 0) {
        console.log('점진적 하이라이트 적용 시작:', data.comparison_result);
        
        // 현재 텍스트를 임시 저장
        const currentText = container.textContent;
        
        // 하이라이트 HTML 생성
        const highlightedHtml = renderDiffHighlight(data.comparison_result);
        
        if (highlightedHtml) {
            // 부드러운 전환을 위해 opacity 조정
            container.style.transition = 'opacity 0.2s ease-in-out';
            container.style.opacity = '0.7';
            
            setTimeout(() => {
                container.innerHTML = highlightedHtml;
                container.classList.add('diff-content');
                container.style.opacity = '1';
                
                // 하이라이트 요소들에 순차적으로 나타나는 효과 적용
                const highlights = container.querySelectorAll('.diff-highlight.inserted');
                highlights.forEach((highlight, index) => {
                    highlight.style.opacity = '0';
                    highlight.style.transform = 'scale(0.95)';
                    
                    setTimeout(() => {
                        highlight.style.transition = 'opacity 0.4s ease-out, transform 0.4s ease-out';
                        highlight.style.opacity = '1';
                        highlight.style.transform = 'scale(1)';
                    }, index * 100); // 100ms씩 지연
                });
            }, 200);
        } else {
            // diff 렌더링 실패 시 일반 텍스트로 폴백
            container.textContent = data.optimized_feedback || currentText;
        }
    } else {
        // Diff 결과가 없는 경우 일반 텍스트로 표시
        if (data.optimized_feedback && 
            (!container.textContent || container.textContent.length < 50)) {
            container.textContent = data.optimized_feedback;
        }
    }
} 