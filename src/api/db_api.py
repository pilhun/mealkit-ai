import os

from dotenv import load_dotenv
from supabase import create_client
from datetime import datetime, timedelta, timezone

# 상위 과정 폴더에 있는 .env를 읽습니다.
load_dotenv(override=True)  # .env 값이 터미널에 남은 예전 값보다 우선 (12-23 관리자 ID 문제)


def get_client():
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        raise Exception("04의 .env에 Supabase URL과 서버용 키를 입력하세요.")
    try:
        return create_client(url, key)
    except Exception:
        raise Exception("Supabase 연결 설정을 확인하세요.") from None
    
def get_ko_time(str_date):
    kst = timezone(timedelta(hours=9))
    iso_date = datetime.fromisoformat(str_date)
    return iso_date.astimezone(kst).strftime("%Y년%m월%d일 %H:%M:%S")

def get_date_key():
    ""
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    return now.strftime("%Y%m%d%H%M%S%f")












