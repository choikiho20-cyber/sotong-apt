"""법인 홈페이지(Pages sotongcorp)에 텔레그램 열쇠 넣기 — 신청이 들어오면 바로 알림.  소통FP(engine/fp/put_secrets_fp.py)와 같은 방식.  (sotong-sites/소통아카데미_put_secrets.py 와 같은 방식)

    대표님만 받기:        python "C:\\Users\\user\\Desktop\\sotong-sites\\sotong-apt\\engine\\corpfp\\put_secrets_corpfp.py"
    다른 분도 같이 받기:  python "...\\put_secrets_corpfp.py" 123456789     (뒤의 숫자 = 그분 텔레그램 Id. 여러 명이면 띄어서)

하는 일: 글해줌 서버의 알림 봇 열쇠(TELEGRAM_BOT_TOKEN·TELEGRAM_CHAT_ID)를 화면에 찍지 않고 Pages 비밀값(TG_TOKEN·TG_CHAT)으로 옮기고,
받는 사람 모두에게 시험 글 한 줄을 보낸 뒤, 다시 올린다(Pages 비밀값은 다시 올려야 반영된다 — 12/16 아카데미에서 겪음).
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

KEY = os.path.expanduser(r"~\.ssh\geulhaejum-key.pem")
HOST = "ubuntu@1.201.126.100"
HERE = os.path.dirname(os.path.abspath(__file__))


def server(name):
    cmd = f"grep -h '^{name}=' ~/blog-auto/.env ~/talkbot/.env 2>/dev/null | head -1 | cut -d= -f2-"
    v = subprocess.run(["ssh", "-i", KEY, HOST, cmd], capture_output=True, text=True).stdout.strip().strip('"')
    if not v:
        raise SystemExit(f"서버에서 {name} 를 못 찾았어요 — 이 줄을 Claude 에게 보여 주세요.")
    return v


def put(name, value):
    # bytes 로 넣는다 — 글자 모드 파이프는 CRLF 가 붙어 값이 어긋난 적이 있음(12/2)
    r = subprocess.run(f"npx --yes wrangler pages secret put {name} --project-name sotongcorp", input=value.encode("utf-8"),
                       capture_output=True, cwd=HERE, shell=True)
    print(f"  {name}: {'✓' if r.returncode == 0 else '실패'}")
    return r.returncode == 0


def hello(token, chat):
    """시험 글 한 줄. 도착하면 True — 번호가 틀렸거나 봇에서 [시작] 을 안 눌렀으면 False."""
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                 data=json.dumps({"chat_id": chat, "text": "🆕 법인 홈페이지 신청 알림이 이 방으로 옵니다. (연결 시험)"}).encode("utf-8"),
                                 headers={"content-type": "application/json"})
    try:
        return urllib.request.urlopen(req, timeout=15).status == 200
    except (urllib.error.URLError, OSError):   # 주소에 열쇠가 들어 있어 오류 내용은 찍지 않는다
        return False


if __name__ == "__main__":
    extra = [a for a in sys.argv[1:] if a.lstrip("-").isdigit()]
    wrong = [a for a in sys.argv[1:] if a not in extra]
    if wrong:
        raise SystemExit(f"숫자가 아닌 값이 있어요: {' '.join(wrong)} — 텔레그램 Id(숫자)만 적어 주세요.")
    token, boss = server("TELEGRAM_BOT_TOKEN"), server("TELEGRAM_CHAT_ID")
    chats = list(dict.fromkeys([boss] + extra))   # 순서 유지·중복 제거
    ok = all([put("TG_TOKEN", token), put("TG_CHAT", ",".join(chats))])
    print("시험 글 도착:")
    arrived = [hello(token, c) for c in chats]
    for i, a in enumerate(arrived):
        who = "대표님" if i == 0 else f"추가 {i} (끝자리 {chats[i][-3:]})"
        print(f"  {who}: {'✓ 도착' if a else '✗ 안 감 — 번호가 맞는지, 「글해줌 알림」 봇에서 [시작] 을 눌렀는지 확인'}")
    if ok:
        print("다시 올리는 중…(1분쯤)")
        ok = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "deploy_corpfp.py")], capture_output=True).returncode == 0
        print(f"  다시 올리기: {'✓' if ok else '실패'}")
    print("✅ 끝났어요. Claude 에게 '넣었어'라고만 말해 주세요." if ok and all(arrived)
          else "⚠️ 위에서 실패·안 감으로 나온 줄을 Claude 에게 보여 주세요(열쇠는 안 찍혀요).")
