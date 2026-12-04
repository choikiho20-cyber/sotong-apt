// 보험 단지 일꾼 입구 — 도구 문(공용 engine/tools_gate.js) + 상품 설명 도구 AI 창구 + 광고 성적표. build.py 가 esbuild 로 dist/_worker.js 한 파일로 묶는다.
// Pages 는 _worker.js 가 있으면 functions/ 를 안 보므로, 옛 functions/api/*.js(보험도구/product/functions)를 여기서 직접 부른다.
//   /api/track            문 밖. 홈페이지 방문·버튼 셈(beacon, POST)만.
//   /tools/api/track      문 안. 성적표 보기(GET) — 12/5 문 밖에선 아무 구글 키로나 남의 성적표가 열렸다 → 도구에 들어온 사람만
//   /tools/api/<창구>      문 안. 구독 쿠키(tools_auth, Path=/tools)가 있어야 닿는다 — AI 요금·공유 상품 서랍은 구독자만(12/2 보안 검토).
//                         그 뒤 창구 자체 열쇠(설계사 본인 구글 키 또는 도구 비밀번호, functions/api/_gate.js)는 그대로.
import gate from './tools_gate.js';
import * as assistant from './api/assistant.js';   // 상담 도우미·녹취 정리(12/2)
import * as coverage from './api/coverage.js';
import * as drawer from './api/drawer.js';
import * as extract from './api/extract.js';
import * as keycheck from './api/keycheck.js';
import * as narrate from './api/narrate.js';
import * as track from './api/track.js';
import * as tts from './api/tts.js';

const TOOL_API = { assistant, coverage, drawer, extract, keycheck, narrate, track, tts };
const call = (mod, request, env) => {
  const fn = mod['onRequest' + request.method[0] + request.method.slice(1).toLowerCase()] || mod.onRequest;
  return fn ? fn({ request, env }) : new Response('Method Not Allowed', { status: 405 });
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/api/track') return request.method === 'POST' ? call(track, request, env) : new Response('Method Not Allowed', { status: 405 });
    // 문을 통과한 요청만 여기로 온다(문이 env.ASSETS.fetch 로 넘김) — 창구면 창구, 아니면 정적 파일
    const assets = { fetch: (req) => {
      const m = new URL(req.url).pathname.match(/^\/tools\/api\/([a-z]+)$/);
      // TOOLS_GATED: 문을 지났다는 표시 — env 는 손님이 못 건드린다(주소 모양으로 문 안을 짐작하지 않게, 12/5 보안 검토)
      return m && TOOL_API[m[1]] ? call(TOOL_API[m[1]], req, { ...env, TOOLS_GATED: true }) : env.ASSETS.fetch(req);
    } };
    return gate.fetch(request, { ...env, ASSETS: assets });
  }
};
