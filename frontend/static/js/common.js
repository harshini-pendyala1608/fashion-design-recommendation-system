/* Shared helpers: API client, session, header, product cards, wishlist, modals, toasts. */

class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

const api = {
  async request(method, url, body) {
    const opts = { method, credentials: 'same-origin', headers: { Accept: 'application/json' } };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(url, opts); } catch { throw new ApiError('Cannot reach the server. Please check your connection.', 0); }
    const data = res.headers.get('content-type')?.includes('application/json') ? await res.json() : null;
    if (!res.ok) throw new ApiError((data && (typeof data.detail === 'string' ? data.detail : 'Invalid input')) || `Request failed (${res.status})`, res.status);
    return data;
  },
  get: (u) => api.request('GET', u),
  post: (u, b = {}) => api.request('POST', u, b),
  put: (u, b = {}) => api.request('PUT', u, b),
  del: (u) => api.request('DELETE', u),
};

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const qs = (k) => new URLSearchParams(location.search).get(k);
const inr = (n) => '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 });

const COLOUR_HEX = {
  Black: '#24242a', White: '#f7f7f4', Navy: '#1f2f57', Beige: '#d9c7a7', Red: '#c0392b', Maroon: '#7b1f2d', Olive: '#6b7a3a',
  Mustard: '#d4a72c', Pink: '#e48aa7', 'Sky Blue': '#8fc3e8', Grey: '#8d929b', Emerald: '#1f8a6a', Lavender: '#b8a6d9', Brown: '#7a5236', Gold: '#caa24a',
};

const session = { user: null, wishlist: new Set() };

async function loadSession() {
  try {
    session.user = await api.get('/api/auth/me');
    if (session.user.role === 'customer') {
      const wl = await api.get('/api/me/wishlist');
      session.wishlist = new Set(wl.map((p) => p.id));
    }
  } catch { session.user = null; }
  return session.user;
}

function renderHeader(active) {
  const u = session.user;
  const links = [['/shop', 'Shop', 'shop'], ['/for-you', 'For you', 'for-you']];
  if (u && u.role === 'customer') links.push(['/account?tab=wishlist', 'Wishlist', 'wishlist']);
  if (u && u.role === 'admin') links.push(['/admin', 'Admin', 'admin']);
  const header = document.createElement('header');
  header.className = 'site-header';
  header.innerHTML = `
    <div class="inner">
      <a class="logo" href="/">Style<span>Sense</span></a>
      <nav>${links.map(([h, l, k]) => `<a href="${h}" class="${k === active ? 'active' : ''}">${l}</a>`).join('')}</nav>
      <form class="header-search" action="/shop" role="search"><input name="q" placeholder="Search kurtas, blazers, sneakers..." aria-label="Search products" value="${esc(active === 'shop' ? qs('q') || '' : '')}"></form>
      <div class="user-area">${u
        ? `<a class="btn btn-sm btn-outline" href="${u.role === 'admin' ? '/admin' : '/account'}">${esc(u.full_name.split(' ')[0])}</a><button class="btn btn-sm btn-primary" id="logoutBtn">Log out</button>`
        : '<a class="btn btn-sm btn-outline" href="/login">Log in</a><a class="btn btn-sm btn-accent" href="/register">Sign up</a>'}</div>
    </div>`;
  document.body.prepend(header);
  const out = $('#logoutBtn');
  if (out) out.addEventListener('click', async () => { await api.post('/api/auth/logout').catch(() => {}); location.href = '/'; });
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = '<div class="container">StyleSense is a portfolio project. The catalogue and outfit data are synthetic and generated for demonstration.</div>';
  document.body.appendChild(footer);
}

/** Product card. `src` tags where the click came from, for recommendation engagement analytics. */
function productCard(p, { src = 'browse', reasons = false } = {}) {
  const saved = session.wishlist.has(p.id);
  const showHeart = !session.user || session.user.role === 'customer';
  return `
    <article class="product-card">
      <a class="thumb" href="/product?id=${p.id}&src=${src}"><img src="${esc(p.image)}" alt="${esc(p.name)}" loading="lazy"></a>
      ${showHeart ? `<button class="heart ${saved ? 'on' : ''}" data-wish="${p.id}" data-src="${src}" aria-label="${saved ? 'Remove from' : 'Save to'} wishlist" aria-pressed="${saved}">${saved ? '♥' : '♡'}</button>` : ''}
      <div class="body">
        <span class="brand">${esc(p.brand)}</span>
        <a class="name" href="/product?id=${p.id}&src=${src}">${esc(p.name)}</a>
        <span class="row"><span class="price">${inr(p.price)}</span><span class="spacer"></span><span class="tag">${esc(p.style)}</span></span>
        ${reasons && p.reasons ? `<ul class="reasons">${p.reasons.slice(0, 2).map((r) => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}
      </div>
    </article>`;
}

function skeletons(n = 8) {
  return `<div class="grid grid-products">${'<div class="skeleton-card"></div>'.repeat(n)}</div>`;
}

function emptyState(icon, title, text, action = '') {
  return `<div class="empty"><div class="icon" aria-hidden="true">${icon}</div><h3>${esc(title)}</h3><p class="small">${esc(text)}</p>${action}</div>`;
}

/** Delegated wishlist toggle for any [data-wish] button on the page. */
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('[data-wish]');
  if (!btn) return;
  e.preventDefault();
  if (!session.user) { location.href = `/login?next=${encodeURIComponent(location.pathname + location.search)}`; return; }
  const id = Number(btn.dataset.wish);
  const saved = session.wishlist.has(id);
  btn.disabled = true;
  try {
    if (saved) { await api.del(`/api/me/wishlist/${id}`); session.wishlist.delete(id); toast('Removed from your wishlist'); }
    else { await api.post(`/api/me/wishlist/${id}`, { source: btn.dataset.src || 'browse' }); session.wishlist.add(id); toast('Saved to your wishlist'); }
    $$(`[data-wish="${id}"]`).forEach((b) => {
      const on = session.wishlist.has(id);
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on);
      if (b.classList.contains('heart')) b.textContent = on ? '♥' : '♡';
      else b.textContent = on ? '♥ Saved to wishlist' : '♡ Save to wishlist';
    });
    document.dispatchEvent(new CustomEvent('wishlist-changed', { detail: { id } }));
  } catch (ex) {
    toast(ex.message, 'error');
  } finally { btn.disabled = false; }
});

function toast(msg, type = '') {
  let host = $('.toast-host');
  if (!host) { host = document.createElement('div'); host.className = 'toast-host'; host.setAttribute('role', 'status'); document.body.appendChild(host); }
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.textContent = msg;
  host.appendChild(t);
  setTimeout(() => t.remove(), 3500);
}

function openModal({ title, body, actions = '' }) {
  const el = document.createElement('div');
  el.className = 'modal-backdrop';
  el.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="modal-head"><h2>${esc(title)}</h2><button class="close-x" aria-label="Close">&times;</button></div>
    <div class="modal-body">${body}</div>${actions ? `<div class="modal-foot">${actions}</div>` : ''}</div>`;
  const close = () => { el.remove(); document.removeEventListener('keydown', onKey); };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  el.addEventListener('click', (e) => { if (e.target === el || e.target.classList.contains('close-x')) close(); });
  document.addEventListener('keydown', onKey);
  document.body.appendChild(el);
  return { el, close };
}

function applyWidths(root = document) {
  $$('[data-w]', root).forEach((el) => { el.style.width = `${Math.max(0, Math.min(100, Number(el.dataset.w)))}%`; });
}

function setBusy(btn, busy, label) {
  if (!btn) return;
  if (busy) { btn.dataset.label = btn.textContent; btn.textContent = label || 'Please wait...'; btn.disabled = true; }
  else { btn.textContent = btn.dataset.label || btn.textContent; btn.disabled = false; }
}
