(async () => {
  await loadSession();
  renderHeader('for-you');
  const app = $('#app');
  app.innerHTML = `<div class="container section"><div class="section-head"><div><h1>Picked for you</h1><p class="muted" id="sub"></p></div><div class="row" id="actions"></div></div><div id="grid">${skeletons(12)}</div></div>`;

  async function load() {
    try {
      const rec = await api.get('/api/recommendations?limit=24');
      const personal = rec.strategy === 'personalised';
      $('#sub').textContent = personal
        ? 'Ranked by similarity to your wishlist and recent views, your saved preferences, your favourite style group, and items that pair with what you have saved.'
        : session.user ? 'You have not saved any preferences or items yet, so these are popular picks.' : 'Popular picks right now. Log in to get recommendations tailored to you.';
      $('#actions').innerHTML = session.user
        ? (session.user.role === 'customer' ? '<a class="btn btn-outline btn-sm" href="/account?tab=preferences">Edit style preferences</a>' : '')
        : '<a class="btn btn-accent btn-sm" href="/login?next=/for-you">Log in for personal picks</a>';
      $('#grid').innerHTML = (!personal && session.user && session.user.role === 'customer'
        ? '<div class="notice">Tell us what you like: <a href="/account?tab=preferences">save your style preferences</a> or tap ♡ on a few items.</div><br>' : '')
        + (rec.items.length ? `<div class="grid grid-products">${rec.items.map((p) => productCard(p, { src: 'for_you', reasons: true })).join('')}</div>`
          : emptyState('&#128717;', 'Nothing to recommend yet', 'The catalogue is empty.'));
    } catch (ex) {
      $('#grid').innerHTML = emptyState('&#9888;', 'Could not load recommendations', ex.message);
    }
  }
  let timer;
  document.addEventListener('wishlist-changed', () => { clearTimeout(timer); timer = setTimeout(load, 800); });
  load();
})();
