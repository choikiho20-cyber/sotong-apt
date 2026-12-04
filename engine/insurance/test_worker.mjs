// 보험 일꾼(dist/_worker.js = 도구 문 + AI 창구) 자체검사. 세대 폴더에서: node ../../engine/insurance/test_worker.mjs  (문 자체는 ../test_tools_gate.mjs)
// A /tools/api/* 는 문 안 — 쿠키 없으면 401 문 화면, 비밀번호 문 쿠키가 있으면 창구가 돈다
// B /api/track 은 문 밖(홈페이지 beacon) — 쿠키 없이 204 · C 문 안 모르는 주소는 정적 파일 · D 옛 /api/<창구> 주소는 창구가 아니라 정적 파일(404)
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { default: worker } = await import(pathToFileURL(process.cwd() + '/dist/_worker.js').href);
const hit = [];
globalThis.fetch = async (url) => { hit.push(String(url)); return { ok: true, status: 200, json: async () => ({ models: [] }) }; };   // 구글 모델 목록 조회 가짜
const db = { prepare: () => ({ bind: () => ({ run: async () => ({}), first: async () => null, all: async () => ({ results: [] }) }) }) };
const env = { TOOLS_PASSWORD: 'longpass1234', DB: db, ASSETS: { fetch: async (r) => new Response('ASSET ' + new URL(r.url).pathname, { status: 200 }) } };
const req = (path, opt = {}) => new Request('https://site.test' + path, opt);
let r = await worker.fetch(req('/tools/api/keycheck', { headers: { 'x-gemini-key': 'AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKE' } }), env);
assert.equal(r.status, 401); assert.match(await r.text(), /업무 도구/); assert.equal(hit.length, 0, '문 밖에서는 창구가 돌지 않는다');
r = await worker.fetch(req('/tools/', { method: 'POST', body: new URLSearchParams({ pw: 'longpass1234' }), headers: { 'Content-Type': 'application/x-www-form-urlencoded' } }), env);
assert.equal(r.status, 303); const jar = r.headers.get('Set-Cookie').split(';')[0];
r = await worker.fetch(req('/tools/api/keycheck', { headers: { Cookie: jar, 'x-gemini-key': 'AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKE' } }), env);
assert.equal(r.status, 200); assert.equal(hit.length, 1); assert.match(hit[0], /generativelanguage\.googleapis\.com/);
r = await worker.fetch(req('/tools/api/assistant', { method: 'POST', headers: { Cookie: jar, 'x-gemini-key': 'AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKE', 'content-type': 'application/json' }, body: JSON.stringify({ mode: 'consult', text: '짧음' }) }), env);
assert.equal(r.status, 400); assert.match((await r.json()).error, /20자/);   // 창구까지 닿아 자체 검사가 돈다(AI 호출 전)
r = await worker.fetch(req('/tools/api/assistant', { method: 'POST', headers: { Cookie: jar, 'x-gemini-key': 'AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKE', 'content-type': 'application/json' }, body: JSON.stringify({ text: '고객 상황 설명이 충분히 길어서 통과 901231-1234567 주민번호 포함' }) }), env);
assert.equal(r.status, 400); assert.match((await r.json()).error, /주민등록번호/);
console.log('A 통과 — /tools/api/* 는 문 안(쿠키 없으면 401, 있으면 창구) · assistant 창구 자체 검사');
r = await worker.fetch(req('/api/track', { method: 'POST', body: JSON.stringify({ type: 'visit', path: '/claim' }) }), env);
assert.equal(r.status, 204);
r = await worker.fetch(req('/api/track', { method: 'POST', body: JSON.stringify({ type: 'sms', path: '/' }) }), env); assert.equal(r.status, 204);   // 12/5 「문자하기」도 센다
r = await worker.fetch(req('/api/track', { method: 'POST', body: JSON.stringify({ type: 'vcard', path: '/' }) }), env); assert.equal(r.status, 400);
// 12/5 문 밖 성적표 보기는 아무 열쇠로도 안 열림(예전엔 아무 구글 키로 열렸다)
r = await worker.fetch(req('/api/track?days=7', { headers: { 'x-gemini-key': 'AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKE' } }), env); assert.equal(r.status, 405); assert.equal(hit.length, 1, '문 밖 성적표는 키 확인조차 안 한다');
r = await worker.fetch(req('/tools/api/track?days=7'), env); assert.equal(r.status, 401);   // 문 안: 쿠키 없으면 문 화면
r = await worker.fetch(req('/tools/api/track?days=7', { headers: { Cookie: jar } }), env); assert.equal(r.status, 200); assert.deepEqual(await r.json(), { days: 7, rows: [] });
const { onRequestGet } = await import(pathToFileURL(process.cwd() + '/../../../보험도구/product/functions/api/track.js').href);   // 창구를 일꾼 없이 /tools/api/ 주소로 직접 불러도 문 안으로 안 믿는다
r = await onRequestGet({ request: req('/tools/api/track?days=7'), env }); assert.equal(r.status, 401); assert.equal(hit.length, 1);
console.log('B 통과 — /api/track beacon 은 문 밖 204(문자 포함), 성적표 보기는 문 안 쿠키로만');
r = await worker.fetch(req('/tools/api/nothing', { headers: { Cookie: jar } }), env); assert.equal(await r.text(), 'ASSET /tools/api/nothing');
r = await worker.fetch(req('/tools/claim/', { headers: { Cookie: jar } }), env); assert.equal(await r.text(), 'ASSET /tools/claim/');
r = await worker.fetch(req('/api/extract', { method: 'POST', body: '{}' }), env); assert.equal(await r.text(), 'ASSET /api/extract');   // 옛 주소는 창구가 아니다
assert.equal(hit.length, 1);
console.log('C·D 통과 — 문 안 정적 파일 그대로, 옛 /api/<창구> 주소는 창구 아님');
