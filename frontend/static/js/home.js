(async () => {
  await loadSession();
  renderHeader('home');
  const app = $('#app');
  const u = session.user;
  app.innerHTML = `
    <section class="hero"><div class="container">
      <div>
        <p class="small">AI-powered fashion discovery</p>
        <h1>Find outfits that fit your style, not just your search.</h1>
        <p>StyleSense learns from what you save and browse, groups the catalogue into style edits, and suggests pieces that complete the look, with a reason for every pick.</p>
        <div class="row"><a class="btn btn-accent" href="${u ? '/for-you' : '/register'}">${u ? 'See your picks' : 'Create your style profile'}</a><a class="btn btn-outline" href="/shop">Browse the shop</a></div>
      </div>
      <div class="hero-tiles" id="heroTiles"></div>
    </div></section>
    <section class="section container">
      <div class="section-head"><div><h2 id="recTitle">${u && u.role === 'customer' ? 'Picked for you' : 'Trending now'}</h2><p class="muted small" id="recSub"></p></div><a class="btn btn-sm btn-outline" href="/for-you">See all</a></div>
      <div id="recs">${skeletons(4)}</div>
    </section>
    <section class="section container">
      <div class="section-head"><div><h2>Style edits</h2><p class="muted small">Groups discovered automatically by K-Means clustering of product attributes.</p></div></div>
      <div class="grid grid-2" id="edits">${'<div class="skeleton-card"></div>'.repeat(2)}</div>
    </section>`;

  try {
    const rec = await api.get('/api/recommendations?limit=8');
    $('#recSub').textContent = rec.strategy === 'personalised'
      ? 'Based on your saved preferences, wishlist and recent views.'
      : 'Most saved and viewed pieces. Log in and save a few items for personalised picks.';
    $('#recs').innerHTML = rec.items.length ? `<div class="grid grid-products">${rec.items.slice(0, 8).map((p) => productCard(p, { src: 'for_you', reasons: rec.strategy === 'personalised' })).join('')}</div>`
      : emptyState('&#128717;', 'No products yet', 'The catalogue is empty.');
    $('#heroTiles').innerHTML = rec.items.slice(0, 3).map((p) => `<img src="${esc(p.image)}" alt="">`).join('');
  } catch (ex) { $('#recs').innerHTML = emptyState('&#9888;', 'Could not load recommendations', ex.message); }

  try {
    const edits = await api.get('/api/collections?per_collection=4');
    $('#edits').innerHTML = edits.length ? edits.map((c) => `
      <a class="edit-card" href="/shop?cluster_id=${c.id}&edit=${encodeURIComponent(c.name)}">
        <div class="edit-thumbs">${c.products.map((p) => `<img src="${esc(p.image)}" alt="${esc(p.name)}" loading="lazy">`).join('')}</div>
        <div class="row"><h3>${esc(c.name)}</h3><span class="spacer"></span><span class="muted small">${c.size} pieces</span></div>
        <p class="small muted">Mostly ${esc(c.top_categories.join(', ').toLowerCase())} in ${esc(c.top_colours.join(', ').toLowerCase())}. Average ${inr(c.avg_price)}.</p>
      </a>`).join('') : emptyState('&#129302;', 'Style edits are not ready', 'An admin needs to train the models first.');
  } catch (ex) { $('#edits').innerHTML = emptyState('&#9888;', 'Could not load style edits', ex.message); }
})();
