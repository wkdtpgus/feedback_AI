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

    if (currentOptionItem) {
        currentOptionItem.classList.remove('recommended');
    }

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
}

// 태스크 패널 제목 업데이트
function updateTaskPanelTitle() {
    const taskPanelTitle = document.getElementById('taskPanelTitle');
    if (taskPanelTitle && state.selectedRecipient) {
        taskPanelTitle.textContent = `${state.selectedRecipient}님의 업무내역`;
    }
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

// 피드백 점수 확인
async function handleFeedbackScore() {
    const feedbackContent = document.getElementById('feedbackContent').value;
    
    if (!feedbackContent.trim()) {
        showNotification('피드백 내용을 입력해주세요.', 'error');
        return;
    }

    showLoading(true);
    
    try {
        const score = calculateMockFeedbackScore(feedbackContent);
        const analysisData = generateScoreAnalysisData(feedbackContent, score);
        
        state.feedbackScore = score;
        state.scoreAnalysisData = analysisData;
        state.isScoreAnalyzed = true;
        
        setTimeout(() => {
            showLoading(false);
            displayScoreResults(score, analysisData);
            updateButtonStates();
            
            // 분석 결과 텍스트 표시 및 추천 스타일 적용
            showAnalysisAndRecommendations(analysisData);
            
            showNotification('피드백 점수가 분석되었습니다!', 'success');
        }, 1500);
        
    } catch (error) {
        showLoading(false);
        console.error('Error analyzing feedback:', error);
        showNotification('점수 분석 중 오류가 발생했습니다.', 'error');
    }
}

// 분석 결과 표시 및 AI 추천 스타일 적용
function showAnalysisAndRecommendations(analysisData) {
    // 1. 분석 결과 텍스트 표시
    const strengthText = document.getElementById('strengthAnalysisText');
    const improvementText = document.getElementById('improvementAnalysisText');
    
    strengthText.textContent = `핵심가치 분석 결과, ${analysisData.recommendedStrengths.join(', ')}이(가) 돋보입니다.`;
    improvementText.textContent = `핵심가치 분석 결과, ${analysisData.recommendedImprovements.join(', ')}을(를) 개선할 수 있습니다.`;
    
    strengthText.classList.add('show');
    improvementText.classList.add('show');

    // 2. 모든 버튼에서 ai-recommended 클래스 제거
    document.querySelectorAll('.option-item.ai-recommended').forEach(item => {
        item.classList.remove('ai-recommended');
    });

    // 3. AI 추천 핵심가치에 ai-recommended 클래스 추가
    analysisData.recommendedStrengths.forEach(value => {
        const strengthOption = document.querySelector(`.strength-option input[value="${value}"]`);
        if (strengthOption) {
            strengthOption.closest('.option-item').classList.add('ai-recommended');
        }
    });

    analysisData.recommendedImprovements.forEach(value => {
        const improvementOption = document.querySelector(`.improvement-option input[value="${value}"]`);
        if (improvementOption) {
            improvementOption.closest('.option-item').classList.add('ai-recommended');
        }
    });
}

// 모의 피드백 점수 계산
function calculateMockFeedbackScore(content) {
    const words = content.split(' ').length;
    const hasPositive = /좋|훌륭|우수|잘|성공|탁월/.test(content);
    const hasImprovement = /개선|보완|향상|발전|더|나은/.test(content);
    const hasSpecific = /구체적|명확|상세|정확/.test(content);
    
    let score = 15; // 기본 점수를 낮게 설정 (30점 만점 기준)
    if (words > 50) score += 3;
    if (words > 100) score += 2;
    if (hasPositive) score += 4;
    if (hasImprovement) score += 4;
    if (hasSpecific) score += 2;
    
    return Math.min(30, score);
}

// 점수 분석 데이터 생성
function generateScoreAnalysisData(content, totalScore) {
    const words = content.split(' ').length;
    const hasPositive = /좋|훌륭|우수|잘|성공|탁월/.test(content);
    const hasImprovement = /개선|보완|향상|발전|더|나은/.test(content);
    const hasSpecific = /구체적|명확|상세|정확/.test(content);
    
    return [
        {
            category: '긍정적 표현',
            score: hasPositive ? 4 : 2,
            weight: 0.3,
            total: (hasPositive ? 4 : 2) * 0.3
        },
        {
            category: '개선 제안',
            score: hasImprovement ? 4 : 1,
            weight: 0.3,
            total: (hasImprovement ? 4 : 1) * 0.3
        },
        {
            category: '구체성',
            score: hasSpecific ? 3 : 1,
            weight: 0.2,
            total: (hasSpecific ? 3 : 1) * 0.2
        },
        {
            category: '분량',
            score: words > 100 ? 3 : words > 50 ? 2 : 1,
            weight: 0.2,
            total: (words > 100 ? 3 : words > 50 ? 2 : 1) * 0.2
        }
    ];
}

// 점수 결과 표시
function displayScoreResults(score, analysisData) {
    // 점수 뱃지 표시
    const scoreBadge = document.getElementById('scoreBadge');
    const scoreValue = document.getElementById('scoreValue');
    if (scoreBadge && scoreValue) {
        scoreValue.textContent = `${score}/30`;
        scoreBadge.style.display = 'flex';
    }

    // 핵심가치 분석 결과 표시
    const analysisResult = document.getElementById('analysisResult');
    if (analysisResult) {
        analysisResult.style.display = 'flex';
    }

    // 점수 상세 진단 탭에 데이터 표시
    populateScoreAnalysisTab(score, analysisData);

    // 추천 핵심가치 애니메이션 시작 (점수 표시 후 약간의 딜레이)
    setTimeout(() => {
        console.log('점수 확인 후 추천 핵심가치 애니메이션 시작');
        const recommended = getRecommendedValues();
        showRecommendedValues(recommended);
    }, 800);

    showNotification(`피드백 점수: ${score}/30점`, 'success');
}

// 점수 상세 진단 탭 데이터 채우기
function populateScoreAnalysisTab(totalScore, analysisData) {
    const scoreTableBody = document.getElementById('scoreTableBody');
    const totalScoreBadge = document.querySelector('.total-score-badge .total-score');
    
    if (totalScoreBadge) {
        totalScoreBadge.textContent = `총점: ${totalScore}점`;
    }
    
    if (scoreTableBody) {
        scoreTableBody.innerHTML = analysisData.map(item => `
            <div class="score-row">
                <div class="category">${item.category}</div>
                <div class="score">${item.score}</div>
                <div class="weight">${(item.weight * 100).toFixed(0)}%</div>
                <div class="total">${item.total.toFixed(1)}</div>
            </div>
        `).join('');
    }
}

// 버튼 상태 업데이트
function updateButtonStates() {
    const scoreBtn = document.getElementById('scoreBtn');
    const aiOptimizeBtn = document.getElementById('aiOptimizeBtn');
    
    if (scoreBtn && state.isScoreAnalyzed) {
        scoreBtn.classList.remove('btn-outline');
        scoreBtn.classList.add('btn-secondary');
        scoreBtn.classList.add('analyzed');
        
        // 버튼 클릭 이벤트를 점수 상세 진단으로 변경
        scoreBtn.removeEventListener('click', handleFeedbackScore);
        scoreBtn.addEventListener('click', openScoreAnalysisTab);
    }
    
    if (aiOptimizeBtn && state.isScoreAnalyzed) {
        aiOptimizeBtn.disabled = false;
    }
}

// 점수 상세 진단 탭 열기
function openScoreAnalysisTab() {
    console.log('=== openScoreAnalysisTab 시작 ===');
    
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    const mainContainer = document.querySelector('.main-container');
    
    console.log('scoreAnalysisTab 요소:', scoreAnalysisTab);
    console.log('mainContainer 요소:', mainContainer);
    console.log('state.isScoreAnalyzed:', state.isScoreAnalyzed);
    console.log('state.feedbackScore:', state.feedbackScore);
    
    if (!state.isScoreAnalyzed) {
        console.log('점수가 분석되지 않아서 함수 종료');
        showNotification('먼저 피드백 점수를 확인해주세요.', 'warning');
        return;
    }
    
    if (scoreAnalysisTab && mainContainer) {
        console.log('탭과 컨테이너가 존재함 - 탭 열기 시작');
        
        // 탭에 open 클래스 추가하여 표시
        scoreAnalysisTab.classList.add('open');
        console.log('탭에 open 클래스 추가');
        
        // 메인 컨테이너 확장
        mainContainer.classList.add('expanded');
        console.log('메인 컨테이너에 expanded 클래스 추가');
        
        // 점수 차트 데이터 채우기
        console.log('populateScoreChart 호출 직전');
        populateScoreChart();
        console.log('populateScoreChart 호출 완료');
        
    } else {
        console.error('scoreAnalysisTab 또는 mainContainer를 찾을 수 없음');
    }
    
    console.log('=== openScoreAnalysisTab 완료 ===');
}

// 점수 차트에 데이터 채우기 (새로운 단순한 방식)
function populateScoreChart() {
    console.log('=== 새로운 populateScoreChart 시작 ===');
    
    const totalScoreBadge = document.querySelector('.total-score');
    console.log('totalScoreBadge 요소:', totalScoreBadge);
    
    if (totalScoreBadge && state.feedbackScore) {
        totalScoreBadge.textContent = `총점: ${state.feedbackScore}점`;
        console.log('총점 설정 완료:', state.feedbackScore);
    } else {
        console.warn('총점 설정 실패 - totalScoreBadge:', totalScoreBadge, 'feedbackScore:', state.feedbackScore);
    }
    
    // 점수 분석 데이터
    const scoreData = [
        { name: '목표 및 결과 중심성', score: 1, maxScore: 5, color: '#fa5252' },
        { name: '표현의 톤과 자세', score: 4, maxScore: 5, color: '#51cf66' },
        { name: '실행가능성', score: 1, maxScore: 5, color: '#fa5252' },
        { name: '감정적 태도', score: 5, maxScore: 5, color: '#51cf66' },
        { name: '수용적 입장성', score: 0, maxScore: 5, color: '#868e96' },
        { name: '미래지향성', score: 2, maxScore: 5, color: '#fa5252' }
    ];
    
    const scoreItems = document.querySelectorAll('.score-item');
    console.log('점수 항목 개수:', scoreItems.length);
    console.log('scoreItems 요소들:', scoreItems);
    
    if (scoreItems.length === 0) {
        console.error('점수 항목을 찾을 수 없습니다!');
        return;
    }
    
    scoreItems.forEach((item, index) => {
        console.log(`처리 중인 항목 ${index}:`, item);
        
        if (index < scoreData.length) {
            const data = scoreData[index];
            
            // 이름과 값 설정
            const nameEl = item.querySelector('.score-item-name');
            const valueEl = item.querySelector('.score-item-value');
            const barEl = item.querySelector('.score-bar');
            
            console.log(`항목 ${index} 요소들:`, {
                nameEl: nameEl,
                valueEl: valueEl,
                barEl: barEl
            });
            
            if (nameEl) {
                nameEl.textContent = data.name;
                console.log(`이름 설정 완료 ${index}: ${data.name}`);
            } else {
                console.error(`nameEl을 찾을 수 없음 - 항목 ${index}`);
            }
            
            if (valueEl) {
                valueEl.textContent = `${data.score}/${data.maxScore}`;
                console.log(`값 설정 완료 ${index}: ${data.score}/${data.maxScore}`);
            } else {
                console.error(`valueEl을 찾을 수 없음 - 항목 ${index}`);
            }
            
            if (barEl) {
                // 바로 최종 상태로 설정 (애니메이션은 CSS에서 처리)
                const percentage = (data.score / data.maxScore) * 100;
                barEl.style.width = `${percentage}%`;
                barEl.style.backgroundColor = data.color;
                
                console.log(`바 설정 완료 ${index} (${data.name}): width=${percentage}%, color=${data.color}`);
            } else {
                console.error(`barEl을 찾을 수 없음 - 항목 ${index}`);
            }
        }
    });
    
    console.log('=== populateScoreChart 완료 ===');
}

// 점수 상세 진단 탭 닫기
function closeScoreAnalysisTab() {
    const scoreAnalysisTab = document.getElementById('scoreAnalysisTab');
    const mainContainer = document.querySelector('.main-container');
    
    if (scoreAnalysisTab && mainContainer) {
        // 탭에서 open 클래스 제거
        scoreAnalysisTab.classList.remove('open');
        
        // 메인 컨테이너 축소
        mainContainer.classList.remove('expanded');
        
        // 모든 추천 애니메이션 제거
        document.querySelectorAll('.tag.recommended').forEach(tag => {
            tag.classList.remove('recommended');
        });
    }
}

// 점수 차트 리셋
function resetScoreChart() {
    const scoreBars = document.querySelectorAll('.score-bar');
    
    scoreBars.forEach(bar => {
        bar.style.width = '0%';
    });
}

// AI 최적화 처리
async function handleAiOptimize() {
    const feedbackContent = document.getElementById('feedbackContent');
    const originalContent = feedbackContent.value;
    
    if (!originalContent.trim()) {
        showNotification('피드백 내용을 입력해주세요.', 'error');
        return;
    }

    showLoading(true);
    
    try {
        // 모의 AI 최적화
        const optimizedContent = optimizeFeedbackContent(originalContent);
        
        setTimeout(() => {
            showLoading(false);
            feedbackContent.value = optimizedContent;
            showNotification('AI 최적화가 완료되었습니다!', 'success');
        }, 2000);
        
    } catch (error) {
        showLoading(false);
        console.error('AI 최적화 오류:', error);
        showNotification('AI 최적화 중 오류가 발생했습니다.', 'error');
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
        if (strengthOption && !strengthOption.checked) {
            const optionItem = strengthOption.closest('.option-item');
            if (optionItem && !optionItem.classList.contains('disabled')) {
                optionItem.classList.add('recommended');
            }
        }
        
        // 개선 영역 체크
        const improvementOption = document.querySelector(`.improvement-option input[value="${value}"]`);
        if (improvementOption && !improvementOption.checked) {
            const optionItem = improvementOption.closest('.option-item');
            if (optionItem && !optionItem.classList.contains('disabled')) {
                optionItem.classList.add('recommended');
            }
        }
    });
}

// 핵심가치 추천 로직 예시 (나중에 실제 AI 추천 로직으로 교체)
function getRecommendedValues() {
    // 예시: 피드백 내용을 분석해서 추천 핵심가치 반환
    // 현재 선택되지 않은 항목들 중에서 추천
    return ['배려심', '리더십']; // 실제로는 AI 분석 결과를 반환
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
    state.hasSelectedTasks = true;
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
    state.isScoreAnalyzed = false;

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
    
    if (state.hasFeedbackContent && state.hasSelectedTasks && !state.isRecommendationShown) {
        console.log('3초 타이머 시작!');
        state.recommendationTimer = setTimeout(() => {
            console.log('타이머 완료 - AI 추천 표시');
            showAiRecommendations();
        }, 3000); // 3초 후 추천 표시
    } else {
        console.log('타이머 시작 조건 불만족');
    }
}

// 전역 활동 감지 설정
function setupActivityDetection() {
    // 클릭 감지만 (마우스 움직임이나 호버는 제외)
    document.addEventListener('click', () => {
        state.lastActivityTime = Date.now();
        // 추천이 표시된 상태에서는 단순 클릭으로 추천을 숨기지 않음
        // 타이머만 리셋
        resetRecommendationTimer();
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
    const shouldShowRecommendation = state.hasFeedbackContent && state.hasSelectedTasks;
    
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
function showAiRecommendations() {
    if (state.isRecommendationShown) return;
    
    console.log('AI 추천 표시 시작');
    
    // 추천할 핵심가치 결정
    const recommendations = getSmartRecommendations();
    
    // 강점 영역 추천 표시
    if (recommendations.strengths && recommendations.strengths.length > 0) {
        recommendations.strengths.forEach(value => {
            const strengthOption = document.querySelector(`.strength-option input[value="${value}"]`);
            if (strengthOption && !strengthOption.checked && !strengthOption.disabled) {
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
            if (improvementOption && !improvementOption.checked && !improvementOption.disabled) {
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

// 스마트 추천 로직
function getSmartRecommendations() {
    const feedbackContent = document.getElementById('feedbackContent').value.toLowerCase();
    const strengths = [];
    const improvements = [];
    
    // 피드백 내용 분석 기반 추천
    if (feedbackContent.includes('협업') || feedbackContent.includes('팀') || feedbackContent.includes('함께')) {
        strengths.push('협동');
    }
    
    if (feedbackContent.includes('리드') || feedbackContent.includes('이끌') || feedbackContent.includes('주도')) {
        strengths.push('리더십');
    }
    
    if (feedbackContent.includes('배려') || feedbackContent.includes('도움') || feedbackContent.includes('친절')) {
        strengths.push('배려심');
    }
    
    if (feedbackContent.includes('도전') || feedbackContent.includes('새로운') || feedbackContent.includes('시도')) {
        strengths.push('도전');
    }
    
    // 개선점 추천 로직 (부족하거나 향상이 필요한 부분)
    if (feedbackContent.includes('부족') || feedbackContent.includes('개선') || feedbackContent.includes('향상')) {
        if (feedbackContent.includes('소통') || feedbackContent.includes('의사표현')) {
            improvements.push('협동');
        }
        if (feedbackContent.includes('주도성') || feedbackContent.includes('적극성')) {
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