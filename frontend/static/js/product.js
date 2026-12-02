(async () => {
  await loadSession();
  renderHeader('shop');
  const app = $('#app');
  const id = Number(qs('id'));
  const src = qs('src') || 'browse';
  let p;
  try { p = await api.get(`/api/products/${id}`); }
  catch (ex) {
    app.innerHTML = `<div class="container section">${emptyState('&#128717;', ex.status === 404 ? 'Product not found' : 'Could not load this product', ex.message, '<a class="btn btn-primary" href="/shop">Back to the shop</a>')}</div>`;
    return;
  }
  document.title = `${p.name} | StyleSense`;
  if (session.user && session.user.role === 'customer') api.post(`/api/me/views/${id}`, { source: src }).catch(() => {});

  const saved = session.wishlist.has(p.id);
  const canSave = !session.user || session.user.role === 'customer';
  app.innerHTML = `
    <div class="container section">
      <p class="small"><a href="/shop">Shop</a> / <a href="/shop?category_group=${encodeURIComponent(p.category_group)}">${esc(p.category_group)}</a> / ${esc(p.category)}</p>
      <div class="product-layout">
        <div class="product-image"><img src="${esc(p.image)}" alt="${esc(p.name)}"></div>
        <div>
          <span class="muted small">${esc(p.brand.toUpperCase())}</span>
          <h1>${esc(p.name)}</h1>
          <div class="big-price">${inr(p.price)}</div>
          <p>${esc(p.description || '')}</p>
          <div class="row">${canSave ? `<button class="btn btn-accent" data-wish="${p.id}" data-src="${esc(src)}">${saved ? '♥ Saved to wishlist' : '♡ Save to wishlist'}</button>` : ''}
            <a class="btn btn-outline" href="/shop?style=${encodeURIComponent(p.style)}">More ${esc(p.style.toLowerCase())}</a></div>
          <table class="attr-table">
            <tr><td>Style</td><td><span class="tag">${esc(p.style)}</span></td></tr>
            <tr><td>Category</td><td>${esc(p.category)} (${esc(p.category_group)})</td></tr>
            <tr><td>Colour</td><td>${esc(p.colour)}</td></tr>
            <tr><td>Material</td><td>${esc(p.material)}</td></tr>
            <tr><td>Occasion</td><td>${esc(p.occasion)}</td></tr>
            <tr><td>Season</td><td>${esc(p.season)}</td></tr>
            ${p.cluster_name ? `<tr><td>Style edit</td><td><a href="/shop?cluster_id=${p.cluster_id}&edit=${encodeURIComponent(p.cluster_name)}">${esc(p.cluster_name)}</a></td></tr>` : ''}
          </table>
        </div>
      </div>
      <section class="section"><div class="section-head"><div><h2>Complete the look</h2><p class="muted small">Complementary pieces found with Apriori association rules on outfit data.</p></div></div><div id="look">${skeletons(4)}</div></section>
      <section class="section"><div class="section-head"><div><h2>Similar pieces</h2><p class="muted small">Closest products in the same K-Means style group and attribute space.</p></div></div><div id="similar">${skeletons(4)}</div></section>
    </div>`;

  const [look, similar] = await Promise.allSettled([api.get(`/api/products/${id}/complete-the-look`), api.get(`/api/products/${id}/similar?limit=8`)]);
  $('#look').innerHTML = look.status === 'fulfilled' && look.value.length
    ? `<div class="grid grid-products">${look.value.map((it) => productCard(it, { src: 'complete_look', reasons: true })).join('')}</div>`
    : emptyState('&#128085;', 'No outfit pairings yet', 'There is not enough outfit data for this kind of item to suggest pairings.');
  $('#similar').innerHTML = similar.status === 'fulfilled' && similar.value.length
    ? `<div class="grid grid-products">${similar.value.map((it) => productCard(it, { src: 'similar', reasons: true })).join('')}</div>`
    : emptyState('&#128269;', 'No similar items', 'Try browsing the shop.');
})();
