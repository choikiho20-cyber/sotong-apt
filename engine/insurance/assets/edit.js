// 관리 화면에 들어와 있는 기기에서만 글 맨 아래 「이 글 수정」 버튼을 보인다.
// 열쇠는 관리 화면 탭(sessionStorage)에만 있으므로, 관리 화면이 남기는 비밀값 없는 표시(bs_admin_token_on)를 본다(12/5).
(function () {
  try { if (!localStorage.getItem('bs_admin_token_on')) return; } catch (e) { return; }
  var slug = location.pathname.split('/').pop().replace(/\.html$/, '');
  var a = document.createElement('a');
  a.className = 'btn btn-line edit-post'; a.href = '../admin#' + encodeURIComponent(slug); a.textContent = '이 글 수정';
  var art = document.querySelector('.article'); if (art) art.appendChild(a);
})();
