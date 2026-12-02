// 관리 화면에 들어와 있는 기기에서만 글 맨 아래 「이 글 수정」 버튼을 보인다(admin.html 과 같은 열쇠 이름).
(function () {
  try { if (!localStorage.getItem('bs_admin_token')) return; } catch (e) { return; }
  var slug = location.pathname.split('/').pop().replace(/\.html$/, '');
  var a = document.createElement('a');
  a.className = 'btn btn-line edit-post'; a.href = '../admin#' + encodeURIComponent(slug); a.textContent = '이 글 수정';
  var art = document.querySelector('.article'); if (art) art.appendChild(a);
})();
