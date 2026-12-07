# 주간 갱신 결과 알림(텔레그램). 실패한 단계가 있거나 DB 가 한도에 다가가면 보낸다.
# 2026-12-07 갱신이 build.py 에서 죽었는데(data/raw/house 를 구로 읽음) 아무 알림이 없어 지나갈 뻔했다.
# continue-on-error 단계(Trend·Academy·Rent·Stay·House)는 실패해도 작업이 성공으로 끝나므로 단계별 결과를 직접 본다.
# 토큰이 없으면 출력만 하고 넘어간다(로컬 실행·시크릿 미등록).
import json, os, urllib.request

LIMIT_MB = 500        # Supabase 무료 DB 한도
WARN_MB = 450         # 적재 중엔 구 하나 + 인덱스 재생성만큼 잠깐 더 커진다(2026-11-17 552MB 까지 간 적 있음)

steps = json.loads(os.environ.get('STEPS') or '{}')
failed = [k for k, v in steps.items() if v.get('outcome') == 'failure']
try:
    size_mb = int(os.environ.get('DB_BYTES') or 0) / 1024 / 1024
except ValueError:
    size_mb = 0

lines = []
if failed:
    lines.append('실패한 단계: ' + ', '.join(failed))
if size_mb >= WARN_MB:
    lines.append(f'DB {size_mb:.0f}MB / 무료 한도 {LIMIT_MB}MB (경고 기준 {WARN_MB}MB 넘음)')
if not lines:
    print(f'이상 없음 · DB {size_mb:.0f}MB')
    raise SystemExit(0)

run = f"{os.environ.get('GITHUB_SERVER_URL')}/{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{os.environ.get('GITHUB_RUN_ID')}"
text = '\n'.join(['🚨 jari 주간 갱신', ''] + [f'✕ {l}' for l in lines] +
                 ([f'· DB {size_mb:.0f}MB / {LIMIT_MB}MB'] if size_mb and size_mb < WARN_MB else []) + ['', run])
print(text)
token, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
if token and chat:
    req = urllib.request.Request(f'https://api.telegram.org/bot{token}/sendMessage',
                                 data=json.dumps({'chat_id': chat, 'text': text, 'disable_web_page_preview': True}).encode(),
                                 headers={'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:   # 알림 실패가 작업 결과를 덮지 않게
        print('텔레그램 전송 실패:', e)
