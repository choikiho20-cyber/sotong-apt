-- 설계사 홈페이지 한 곳(sotongfp) 명단. deploy_fp.py 가 매번 돌린다(있으면 그대로).
CREATE TABLE IF NOT EXISTS planners (
  id TEXT PRIMARY KEY,                 -- 주소 /<id>/ (영문 소문자·숫자·하이픈)
  name TEXT NOT NULL, region TEXT NOT NULL, phone TEXT NOT NULL, email TEXT NOT NULL, kakao TEXT NOT NULL,
  tagline TEXT NOT NULL, intro TEXT NOT NULL DEFAULT '',
  agency TEXT NOT NULL, agency_reg TEXT NOT NULL, reg TEXT NOT NULL,   -- 법정 표기(소속 대리점·등록번호)
  review TEXT NOT NULL DEFAULT '', review_valid TEXT NOT NULL DEFAULT '',   -- 준법감시 확인필(나중에 본인이 넣음)
  photo TEXT,                          -- jpg base64 (300KB 안)
  pw TEXT NOT NULL,                    -- pbkdf2$회수$소금$해시
  consent_at TEXT, consent_mkt INTEGER NOT NULL DEFAULT 0, terms_ver TEXT,   -- 동의 ①② 시각 · ③ 마케팅(선택)
  verified_at TEXT,                    -- 운영자가 등록번호 확인 → 검색 공개
  status TEXT NOT NULL DEFAULT 'active',   -- active / suspended
  source TEXT NOT NULL DEFAULT 'apply',    -- apply(본인 신청) / import(엑셀 일괄)
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL, last_login TEXT NOT NULL
);
-- 이메일 하나에 홈페이지 하나(1/2) — 한꺼번에 들어온 두 신청이 둘 다 확인을 지나가도 여기서 막힌다
CREATE UNIQUE INDEX IF NOT EXISTS planners_email ON planners(email);
CREATE TABLE IF NOT EXISTS notices (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, body TEXT NOT NULL, link TEXT, link_label TEXT,
  target TEXT NOT NULL DEFAULT '*',    -- * / 아이디,아이디 / 지역:제천
  starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notice_reads (notice_id INTEGER, planner_id TEXT, at TEXT, PRIMARY KEY (notice_id, planner_id));
CREATE TABLE IF NOT EXISTS fails (k TEXT PRIMARY KEY, n INTEGER NOT NULL, until TEXT NOT NULL);
-- 글해줌이 보낸 글(12/25). slug = 한국 날짜-그날 순번(2026-12-25-1), 주소 /<아이디>/posts/<slug>. body 는 마크다운(태그 없음).
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, planner_id TEXT NOT NULL, slug TEXT NOT NULL,
  title TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '', keywords TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, day TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'published',   -- published / held(심의 자동점검에 걸림) / hidden(본인이 내림)
  hold_reason TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
  UNIQUE (planner_id, slug)
);
-- 글해줌 연결 코드의 회차 — 본인이 「새로 만들기」를 누르면 +1, 옛 코드는 못 쓴다. 줄이 없으면 0.
CREATE TABLE IF NOT EXISTS post_codes (planner_id TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0);
-- 요금제·운영자 메모(1/2). 명단 표에 칸을 더하지 않고 따로 둔다(이 파일을 매번 돌려도 되게). plan = worker.js PLANS. 줄이 없으면 미정.
CREATE TABLE IF NOT EXISTS plans (planner_id TEXT PRIMARY KEY, plan TEXT NOT NULL DEFAULT '', memo TEXT NOT NULL DEFAULT '');
