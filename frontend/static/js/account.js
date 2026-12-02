(async () => {
  await loadSession();
  if (!session.user) { location.href = '/login?next=' + encodeURIComponent(location.pathname + location.search); return; }
  if (session.user.role === 'admin') { location.href = '/admin'; return; }
  renderHeader(qs('tab') === 'wishlist' ? 'wishlist' : '');
  const app = $('#app');
  let tab = qs('tab') || 'preferences';
  let meta;
  try { meta = await api.get('/api/meta'); } catch (ex) { app.innerHTML = emptyState('&#9888;', 'Could not load', ex.message); return; }

  function shell() {
    app.innerHTML = `<div class="container section">
      <h1>Hi, ${esc(session.user.full_name.split(' ')[0])}</h1>
      ${qs('welcome') ? '<div class="notice">Your account is ready. Pick a few styles and colours below so your recommendations start personal from day one.</div><br>' : ''}
      <div class="tabs">${[['preferences', 'Style preferences'], ['wishlist', 'Wishlist'], ['history', 'Recently viewed']]
        .map(([k, l]) => `<button data-tab="${k}" class="${k === tab ? 'active' : ''}">${l}</button>`).join('')}</div>
      <div id="tabBody">${skeletons(4)}</div></div>`;
  }

  async function preferences() {
    const prefs = await api.get('/api/me/preferences');
    const chips = (field, options) => options.map((o) => `<button type="button" class="chip ${prefs[field].includes(o) ? 'on' : ''}" data-pref="${field}" data-value="${esc(o)}">${esc(o)}</button>`).join(' ');
    $('#tabBody').innerHTML = `
      <form class="card form" id="prefForm">
        <p class="muted small">These guide your recommendations alongside what you save and browse. Choose as many as you like.</p>
        <div><h3>Styles you like</h3><div class="row">${chips('styles', meta.styles)}</div></div>
        <div><h3>Favourite colours</h3><div class="row">${chips('colours', meta.colours)}</div></div>
        <div><h3>Occasions you shop for</h3><div class="row">${chips('occasions', meta.occasions)}</div></div>
        <label>Budget per item (₹) <input type="number" name="budget_max" min="200" max="100000" step="100" value="${prefs.budget_max ?? ''}" placeholder="No limit"></label>
        <div class="row"><button class="btn btn-primary" type="submit">Save preferences</button><a class="btn btn-outline" href="/for-you">See my picks</a></div>
      </form>`;
    $('#prefForm').addEventListener('click', (e) => {
      const c = e.target.closest('[data-pref]');
      if (c) c.classList.toggle('on');
    });
    $('#prefForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pick = (f) => $$(`[data-pref="${f}"].on`).map((b) => b.dataset.value);
      const budget = e.target.budget_max.value;
      try {
        await api.put('/api/me/preferences', { styles: pick('styles'), colours: pick('colours'), occasions: pick('occasions'), budget_max: budget ? Number(budget) : null });
        toast('Preferences saved. Your picks have been updated.');
      } catch (ex) { toast(ex.message, 'error'); }
    });
  }

  async function wishlist() {
    const items = await api.get('/api/me/wishlist');
    $('#tabBody').innerHTML = items.length
      ? `<p class="muted small">${items.length} saved item${items.length === 1 ? '' : 's'}. Saved items carry the most weight in your recommendations.</p><div class="grid grid-products">${items.map((p) => productCard(p, { src: 'wishlist' })).join('')}</div>`
      : emptyState('♡', 'Your wishlist is empty', 'Tap the heart on any product to save it here.', '<a class="btn btn-primary" href="/shop">Start browsing</a>');
  }

  async function historyTab() {
    const items = await api.get('/api/me/history?limit=40');
    $('#tabBody').innerHTML = items.length
      ? `<div class="row"><p class="muted small">Your most recently viewed products.</p><span class="spacer"></span><button class="btn btn-sm btn-danger" id="clearHistory">Clear history</button></div><br>
         <div class="grid grid-products">${items.map((p) => productCard(p, { src: 'history' })).join('')}</div>`
      : emptyState('&#128065;', 'No browsing history yet', 'Products you open will appear here.', '<a class="btn btn-primary" href="/shop">Browse the shop</a>');
    const btn = $('#clearHistory');
    if (btn) btn.addEventListener('click', async () => { await api.del('/api/me/history'); toast('History cleared'); historyTab(); });
  }

  async function render() {
    shell();
    try { await ({ preferences, wishlist, history: historyTab }[tab] || preferences)(); }
    catch (ex) { $('#tabBody').innerHTML = emptyState('&#9888;', 'Could not load', ex.message); }
  }
  app.addEventListener('click', (e) => {
    const t = e.target.closest('[data-tab]');
    if (t) { tab = t.dataset.tab; history.replaceState(null, '', `/account?tab=${tab}`); render(); }
  });
  document.addEventListener('wishlist-changed', () => { if (tab === 'wishlist') wishlist(); });
  render();
})();
