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
    'it_keywords': [
        'IT', '소프트웨어', 'SW', 'AI', '인공지능',
        '정보시스템', '전산', '홈페이지', '웹', '앱',
        '플랫폼', '데이터', '클라우드', '서버',
        'ERP', 'CRM', 'LMS', '학사행정', '포털',
        '시스템 구축', '시스템구축', '정보화', 'ICT',
        '네트워크', '보안', '전자결재', '그룹웨어',
        '솔루션', '디지털', '온라인', 'IoT', '사물인터넷',
        '블록체인', '메타버스', 'VR', 'AR', 'XR',
        '빅데이터', '머신러닝', '딥러닝', '챗봇',
        '전자출결', '스마트캠퍼스', 'DX', '디지털전환',
    ],
    'bid_keywords': [
        '입찰', '공고', '견적', '제안', 'RFP', '용역',
        '구매', '조달', '발주', '수의계약', '제안서',
        '업체선정', '업체 선정', '사업자 선정', '사업자선정',
    ],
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
