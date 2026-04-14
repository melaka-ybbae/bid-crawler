"""설정 관리 모듈"""
import json
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, 'config.json')
DATA_DIR = os.path.join(APP_DIR, 'data')
LATEST_FILE = os.path.join(DATA_DIR, 'latest.json')
HISTORY_FILE = os.path.join(DATA_DIR, 'history.json')

DEFAULT_CONFIG = {
    'api_key': '',
    'auto_run': False,
    'interval_minutes': 60,
    'search_days': 30,
    # IT/SW 관련 키워드 (한 번이라도 매칭되면 IT 입찰로 판단)
    # 영문 약어는 단어 경계로 매칭됨 (IT, AI, SW 등은 단어 단위)
    'it_keywords': [
        # 영문 약어 (단어 경계 매칭)
        'IT', 'SW', 'AI', 'ICT', 'ERP', 'CRM', 'LMS', 'IoT',
        'DX', 'VR', 'AR', 'XR', 'API', 'SaaS', 'BI',
        # 한글 키워드 (substring 매칭)
        '소프트웨어', '인공지능', '정보시스템', '전산', '홈페이지',
        '웹사이트', '모바일앱', '플랫폼', '데이터', '클라우드',
        '서버', '학사행정', '포털', '시스템 구축', '시스템구축',
        '정보화', '네트워크', '보안', '전자결재', '그룹웨어',
        '솔루션', '디지털', '사물인터넷', '블록체인', '메타버스',
        '빅데이터', '머신러닝', '딥러닝', '챗봇', '전자출결',
        '스마트캠퍼스', '디지털전환', '데이터베이스', '프로그램',
        '소프트웨어', '시스템 유지보수', '시스템유지보수',
        '유지관리', 'PACS', 'EMR', '전산장비',
    ],
    # 입찰성격 키워드 (게시판 크롤링용 - 입찰/조달 글만 거르기 위함)
    'bid_keywords': [
        '입찰', '공고', '견적', '제안', 'RFP', '용역',
        '구매', '조달', '발주', '수의계약', '제안서',
        '업체선정', '업체 선정', '사업자 선정', '사업자선정',
    ],
    # 블랙리스트: 제목/설명에 이 키워드가 있으면 제외 (의료기기·마케팅·일반물품 등)
    'blacklist_keywords': [
        # 의료기기·소모품 (대학병원 노이즈)
        '의료기기', '위생재료', '시약', '검사키트', '진단키트',
        'Microtome', 'Ligasure', 'Patient Monitor', 'Electrocardiography',
        'Sputtering', '내시경', '초음파', 'X-RAY', 'X-ray', '엑스선',
        'CT ', 'MRI', '카테터', '주사기', '봉합사',
        # 실험·연구 소모품
        '시약 ', '시료', '배지', '항체', 'Gene Panel', '시퀀싱',
        # 마케팅/홍보/입시 (IT 키워드와 함께 잡히는 노이즈)
        '입시 홍보', '입학 홍보', '광고 대행', '광고대행',
        '프로모션 대행', 'SNS 홍보', 'SNS홍보', 'CM 제작',
        # 일반 물품·시설
        '교복', '체육복', '식자재', '청소', '경비',
        '임대차', '리스', '차량', '가구', '조경',
    ],
    # 카테고리 분류 규칙: 우선순위 순. 매칭되는 첫 카테고리로 분류.
    # 키워드는 substring 매칭 (대소문자 무시)
    'categories': [
        {'name': '보안', 'keywords': ['보안', '방화벽', '백신', '암호화', 'security', 'firewall']},
        {'name': '의료IT', 'keywords': ['pacs', 'emr', 'his', 'ocs', '의료정보', '병원정보', '의료영상']},
        {'name': 'AI/데이터', 'keywords': ['ai', '인공지능', '머신러닝', '딥러닝', '빅데이터', '챗봇', 'gpu', '데이터 분석', '데이터분석']},
        {'name': '클라우드', 'keywords': ['클라우드', 'cloud', 'aws', 'azure', 'gcp', 'saas']},
        {'name': '학사/포털', 'keywords': ['학사', 'lms', '포털', '전자출결', '스마트캠퍼스', '학생']},
        {'name': '웹/앱', 'keywords': ['홈페이지', '웹사이트', '모바일앱', '앱 개발', '앱개발', 'web']},
        {'name': '소프트웨어', 'keywords': ['라이선스', '라이센스', 'license', 'microsoft', 'adobe', '소프트웨어 구매', 'sw 구매']},
        {'name': '인프라/네트워크', 'keywords': ['서버', '네트워크', '전산장비', '스위치', '백본', '스토리지']},
        {'name': '시스템구축', 'keywords': ['시스템 구축', '시스템구축', '정보시스템', 'isp', '정보화 전략']},
        {'name': '유지보수', 'keywords': ['유지보수', '유지관리', '운영지원']},
    ],
    # 기관 분류용 (자동 판정)
    # 사용자가 칩 UI에서 토글할 기본 분류 목록
    'org_types': ['대학', '대학병원', '산학협력단', '연구기관', '공공기관', '기타'],
}


def load_config():
    """설정 파일 로드. 없으면 기본값 반환."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            # 누락된 키 기본값으로 채우기
            for k, v in DEFAULT_CONFIG.items():
                if k not in cfg:
                    cfg[k] = v
            return cfg
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    """설정 파일 저장."""
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def ensure_data_dir():
    """data 디렉토리 생성."""
    os.makedirs(DATA_DIR, exist_ok=True)


def load_json(filepath):
    """JSON 파일 로드."""
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_json(filepath, data):
    """JSON 파일 저장."""
    ensure_data_dir()
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_history():
    return load_json(HISTORY_FILE)


def save_history(bids):
    """히스토리 저장 (중복 제거, 최근 500건)."""
    history = load_json(HISTORY_FILE)
    id_set = set()
    merged = []
    for bid in list(bids) + history:
        bid_id = bid.get('id', '')
        if bid_id and bid_id not in id_set:
            id_set.add(bid_id)
            merged.append(bid)
    save_json(HISTORY_FILE, merged[:500])


def save_latest(bids):
    save_json(LATEST_FILE, bids)
