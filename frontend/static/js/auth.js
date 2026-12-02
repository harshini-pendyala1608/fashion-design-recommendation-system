(async () => {
  const isRegister = location.pathname.startsWith('/register');
  await loadSession();
  const next = qs('next') && qs('next').startsWith('/') && !qs('next').startsWith('//') ? qs('next') : null;
  if (session.user) { location.href = next || (session.user.role === 'admin' ? '/admin' : '/for-you'); return; }
  renderHeader('');
  $('#app').innerHTML = `
    <div class="container"><div class="card auth-card">
      <h1>${isRegister ? 'Create your account' : 'Welcome back'}</h1>
      <p class="muted small">${isRegister ? 'Save favourites and get recommendations that learn your style.' : 'Log in to see your wishlist and personal picks.'}</p>
      <form class="form" id="authForm" novalidate>
        ${isRegister ? '<label>Full name <input name="full_name" required maxlength="100" autocomplete="name"></label>' : ''}
        <label>Email <input name="email" type="email" required autocomplete="email"></label>
        <label>Password <input name="password" type="password" required autocomplete="${isRegister ? 'new-password' : 'current-password'}">
          ${isRegister ? '<span class="hint">At least 8 characters, with a letter and a number</span>' : ''}</label>
        <div class="form-error hidden" id="err" role="alert"></div>
        <button class="btn btn-primary btn-block" type="submit">${isRegister ? 'Create account' : 'Log in'}</button>
      </form>
      <p class="small muted">${isRegister ? 'Already have an account? <a href="/login">Log in</a>' : 'New to StyleSense? <a href="/register">Create an account</a>'}</p>
    </div></div>`;
  const form = $('#authForm');
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const err = $('#err'); err.classList.add('hidden');
    const data = Object.fromEntries(new FormData(form));
    if (Object.values(data).some((v) => !String(v).trim())) { err.textContent = 'Please fill in every field.'; err.classList.remove('hidden'); return; }
    const btn = form.querySelector('button');
    setBusy(btn, true);
    try {
      const user = await api.post(isRegister ? '/api/auth/register' : '/api/auth/login', data);
      location.href = next || (user.role === 'admin' ? '/admin' : isRegister ? '/account?tab=preferences&welcome=1' : '/for-you');
    } catch (ex) { err.textContent = ex.message; err.classList.remove('hidden'); setBusy(btn, false); }
  });
})();
