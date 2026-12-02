(async () => {
  await loadSession();
  if (!session.user) { location.href = '/login?next=/admin'; return; }
  if (session.user.role !== 'admin') { location.href = '/'; return; }
  renderHeader('admin');
  const app = $('#app');
  let tab = qs('tab') || 'catalogue';
  const meta = await api.get('/api/meta');
  const cat = { q: '', status: 'all', page: 1 };

  function shell() {
    app.innerHTML = `<div class="container section">
      <div class="section-head"><div><h1>Store admin</h1><p class="muted small">Manage the catalogue, inspect the machine learning models and track engagement.</p></div></div>
      <div class="tabs">${[['catalogue', 'Catalogue'], ['models', 'ML models'], ['analytics', 'Engagement']].map(([k, l]) => `<button data-tab="${k}" class="${k === tab ? 'active' : ''}">${l}</button>`).join('')}</div>
      <div id="tabBody">${skeletons(4)}</div></div>`;
  }

  /* ---------------- Catalogue ---------------- */
  async function catalogue() {
    const data = await api.get(`/api/admin/products?page=${cat.page}&page_size=20&status=${cat.status}${cat.q ? '&q=' + encodeURIComponent(cat.q) : ''}`);
    $('#tabBody').innerHTML = `
      <div class="toolbar">
        <input id="catSearch" placeholder="Search products" value="${esc(cat.q)}" class="w-auto">
        <select id="catStatus"><option value="all">All products</option><option value="active">Active</option><option value="inactive">Inactive</option></select>
        <span class="spacer"></span><span class="muted small">${data.total} products</span>
        <button class="btn btn-accent" id="newProduct">+ Add product</button>
      </div>
      <div class="card table-wrap"><table class="data">
        <thead><tr><th></th><th>Product</th><th>Category</th><th>Style</th><th>Price</th><th>Style edit</th><th>Status</th><th></th></tr></thead>
        <tbody>${data.items.map((p) => `<tr>
          <td><img src="${esc(p.image)}" alt=""></td>
          <td><strong>${esc(p.name)}</strong><div class="small muted">${esc(p.brand)} &middot; #${p.id}</div></td>
          <td>${esc(p.category)}</td><td><span class="tag">${esc(p.style)}</span></td><td>${inr(p.price)}</td>
          <td class="small">${esc(p.cluster_name || 'Not clustered yet')}</td>
          <td>${p.is_active ? '<span class="tag tag-sage">Active</span>' : '<span class="tag badge-off">Inactive</span>'}</td>
          <td class="row"><button class="btn btn-sm btn-outline" data-edit="${p.id}">Edit</button>
            ${p.is_active ? `<button class="btn btn-sm btn-danger" data-deactivate="${p.id}">Remove</button>` : `<button class="btn btn-sm btn-outline" data-restore="${p.id}">Restore</button>`}</td>
        </tr>`).join('') || `<tr><td colspan="8">${emptyState('&#128269;', 'No products found', 'Try another search.')}</td></tr>`}</tbody>
      </table></div>
      <div class="pager">${data.pages > 1 ? `<button class="chip" data-cpage="${Math.max(1, cat.page - 1)}" ${cat.page === 1 ? 'disabled' : ''}>Previous</button>
        <span class="muted small">Page ${cat.page} of ${data.pages}</span>
        <button class="chip" data-cpage="${Math.min(data.pages, cat.page + 1)}" ${cat.page === data.pages ? 'disabled' : ''}>Next</button>` : ''}</div>`;
    $('#catStatus').value = cat.status;
    let t;
    $('#catSearch').addEventListener('input', (e) => { clearTimeout(t); t = setTimeout(() => { cat.q = e.target.value; cat.page = 1; catalogue(); }, 350); });
    $('#catStatus').addEventListener('change', (e) => { cat.status = e.target.value; cat.page = 1; catalogue(); });
    window._catItems = Object.fromEntries(data.items.map((p) => [p.id, p]));
  }

  const opts = (list, sel) => list.map((o) => `<option ${o === sel ? 'selected' : ''}>${esc(o)}</option>`).join('');

  function productForm(p = null) {
    const m = openModal({
      title: p ? 'Edit product' : 'Add product',
      body: `<form class="form" id="pForm" novalidate>
        <div class="form-row"><label>Name <input name="name" required maxlength="150" value="${esc(p?.name || '')}"></label>
          <label>Brand <input name="brand" required maxlength="80" value="${esc(p?.brand || '')}"></label></div>
        <label>Description <textarea name="description" maxlength="2000">${esc(p?.description || '')}</textarea></label>
        <div class="form-row">
          <label>Category <select name="category">${opts(meta.categories, p?.category)}</select></label>
          <label>Colour <select name="colour">${opts(meta.colours, p?.colour)}</select></label>
          <label>Material <select name="material">${opts(meta.materials, p?.material)}</select></label>
        </div>
        <div class="form-row">
          <label>Occasion <select name="occasion">${opts(meta.occasions, p?.occasion)}</select></label>
          <label>Season <select name="season">${opts(meta.seasons, p?.season)}</select></label>
          <label>Price (₹) <input name="price" type="number" min="1" step="1" required value="${p ? p.price : ''}"></label>
        </div>
        <div class="form-row">
          <label>Style <select name="style"><option value="">Let the model predict it</option>${opts(meta.styles, p?.style)}</select>
            <span class="hint">Leave empty and the style classifier fills it in on save.</span></label>
          <label>Image URL (optional) <input name="image_url" placeholder="https://..." value="${esc(p?.image_url || '')}"></label>
        </div>
        <div><button type="button" class="btn btn-sm btn-outline" id="suggest">Suggest style with ML</button> <span id="suggestion" class="small"></span></div>
        <div class="form-error hidden" id="pErr"></div></form>`,
      actions: '<button class="btn btn-outline" data-act="cancel">Cancel</button><button class="btn btn-primary" data-act="save">Save product</button>',
    });
    const form = $('#pForm', m.el);
    const read = () => {
      const d = Object.fromEntries(new FormData(form));
      return { ...d, price: d.price ? Number(d.price) : null, style: d.style || null, image_url: d.image_url || null, description: d.description || null };
    };
    $('#suggest', m.el).addEventListener('click', async () => {
      const d = read();
      if (!d.price) { $('#suggestion', m.el).textContent = 'Enter a price first.'; return; }
      try {
        const r = await api.post('/api/admin/ml/predict-style', { category: d.category, colour: d.colour, occasion: d.occasion, season: d.season, material: d.material, price: d.price });
        $('#suggestion', m.el).innerHTML = `Predicted <strong>${esc(r.style)}</strong> (${(r.confidence * 100).toFixed(1)}% confident). Next: ${r.probabilities.slice(1, 3).map((x) => `${esc(x.style)} ${Math.round(x.probability * 100)}%`).join(', ')}`;
        form.style.value = r.style;
      } catch (ex) { $('#suggestion', m.el).textContent = ex.message; }
    });
    m.el.addEventListener('click', async (e) => {
      const act = e.target.dataset && e.target.dataset.act;
      if (act === 'cancel') return m.close();
      if (act !== 'save') return;
      const err = $('#pErr', m.el); err.classList.add('hidden');
      setBusy(e.target, true, 'Saving...');
      try {
        const res = p ? await api.put(`/api/admin/products/${p.id}`, read()) : await api.post('/api/admin/products', read());
        m.close();
        toast(res.predicted_style ? `Saved. Style predicted as ${res.predicted_style.style}.` : 'Product saved.');
        catalogue();
      } catch (ex) { err.textContent = ex.message; err.classList.remove('hidden'); setBusy(e.target, false); }
    });
  }

  /* ---------------- Models ---------------- */
  async function models() {
    let m;
    try { m = await api.get('/api/admin/ml/metrics'); }
    catch (ex) { $('#tabBody').innerHTML = emptyState('&#129302;', 'Models are not trained yet', ex.message, '<button class="btn btn-accent" id="retrain">Train models now</button>'); return; }
    const c = m.classification, k = m.clustering, a = m.association;
    const maxCell = Math.max(...c.confusion_matrix.flat());
    const heat = (v) => { const alpha = maxCell ? v / maxCell : 0; return `rgba(181,83,47,${(0.08 + alpha * 0.8).toFixed(2)})`; };
    const sil = Object.entries(k.silhouette_by_k);
    const maxSil = Math.max(...sil.map(([, v]) => v));
    $('#tabBody').innerHTML = `
      <div class="row"><p class="muted small">Version ${esc(m.version)}, trained ${new Date(m.trained_at).toLocaleString()} on ${m.data.products} products and ${m.data.baskets} baskets in ${m.duration_seconds}s.</p>
        <span class="spacer"></span><button class="btn btn-accent" id="retrain">Retrain models</button></div>
      <div class="grid grid-4">
        <div class="card stat"><div class="value">${(c.accuracy * 100).toFixed(1)}%</div><div class="label">Style classifier test accuracy</div></div>
        <div class="card stat"><div class="value">${c.macro_f1.toFixed(3)}</div><div class="label">Macro F1 (test set)</div></div>
        <div class="card stat"><div class="value">${k.k}</div><div class="label">Style groups (K-Means)</div></div>
        <div class="card stat"><div class="value">${a.rule_count}</div><div class="label">Association rules (lift &gt; 1)</div></div>
      </div><br>
      <div class="grid grid-2">
        <div class="card">
          <h2>Classification: ${esc(c.model)}</h2>
          <p class="small muted">Chosen by 5-fold cross-validated macro F1 (${Object.entries(c.cv_macro_f1).map(([n, v]) => `${esc(n)} ${v}`).join(', ')}). Evaluated once on a held-out test set of ${c.test_size} products. Majority-class baseline accuracy: ${(c.baseline_accuracy * 100).toFixed(1)}%.</p>
          <div class="table-wrap"><table class="data heat"><thead><tr><th>Actual \\ Predicted</th>${c.labels.map((l) => `<th>${esc(l)}</th>`).join('')}</tr></thead>
            <tbody>${c.confusion_matrix.map((row, i) => `<tr><th>${esc(c.labels[i])}</th>${row.map((v) => `<td data-heat="${heat(v)}">${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
          <br><div class="table-wrap"><table class="data"><thead><tr><th>Style</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr></thead>
            <tbody>${c.labels.map((l) => { const r = c.per_class[l]; return `<tr><td>${esc(l)}</td><td>${r.precision}</td><td>${r.recall}</td><td>${r['f1-score']}</td><td>${r.support}</td></tr>`; }).join('')}</tbody></table></div>
        </div>
        <div class="card">
          <h2>Clustering: K-Means</h2>
          <p class="small muted">k chosen by silhouette score. Agreement with the hidden style label (adjusted Rand index): ${k.adjusted_rand_vs_style}. One-hot fashion attributes overlap heavily, so silhouette scores are naturally low.</p>
          ${sil.map(([kk, v]) => `<div class="bar-line"><span>k = ${kk}${Number(kk) === k.k ? ' (chosen)' : ''}</span><div class="bar sage"><span data-w="${(v / maxSil) * 100}"></span></div><span>${v}</span></div>`).join('')}
          <br><div class="table-wrap"><table class="data"><thead><tr><th>Style edit</th><th>Size</th><th>Top categories</th><th>Avg price</th></tr></thead>
            <tbody>${k.clusters.map((cl) => `<tr><td><a href="/shop?cluster_id=${cl.id}&edit=${encodeURIComponent(cl.name)}">${esc(cl.name)}</a></td><td>${cl.size}</td><td class="small">${esc(cl.top_categories.join(', '))}</td><td>${inr(cl.avg_price)}</td></tr>`).join('')}</tbody></table></div>
        </div>
      </div><br>
      <div class="card"><h2>Association rules: Apriori</h2>
        <p class="small muted">Minimum support ${a.min_support}, minimum confidence ${a.min_confidence}. Items are style + category tokens. Top 25 rules by lift:</p>
        <div class="table-wrap"><table class="data"><thead><tr><th>If an outfit has</th><th>It also has</th><th>Support</th><th>Confidence</th><th>Lift</th></tr></thead>
          <tbody>${a.top_rules.map((r) => `<tr><td>${esc(r.antecedents.join(' + '))}</td><td>${esc(r.consequent)}</td><td>${r.support}</td><td>${(r.confidence * 100).toFixed(0)}%</td><td>${r.lift}</td></tr>`).join('')}</tbody></table></div>
      </div>
      ${c.top_features ? `<br><div class="card"><h2>Most influential features</h2>${c.top_features.map((f) => `<div class="bar-line"><span>${esc(f.feature)}</span><div class="bar"><span data-w="${(f.importance / c.top_features[0].importance) * 100}"></span></div><span>${f.importance}</span></div>`).join('')}</div>` : ''}`;
    $$('[data-heat]').forEach((td) => { td.style.background = td.dataset.heat; });
    applyWidths($('#tabBody'));
  }

  /* ---------------- Analytics ---------------- */
  async function analytics() {
    const a = await api.get('/api/admin/analytics');
    const pct = (v) => (v === null ? 'No data yet' : `${(v * 100).toFixed(1)}%`);
    const sources = Object.entries(a.views_by_source).sort((x, y) => y[1] - x[1]);
    const maxS = Math.max(1, ...sources.map(([, v]) => v));
    const list = (rows) => rows.length ? rows.map((r) => `<tr><td><a href="/product?id=${r.id}">${esc(r.name)}</a></td><td>${r.count}</td></tr>`).join('') : '<tr><td colspan="2" class="muted">No data yet</td></tr>';
    $('#tabBody').innerHTML = `
      <p class="muted small">Measured from interactions recorded in this database. Numbers grow as people use the store.</p>
      <div class="grid grid-4">
        <div class="card stat"><div class="value">${a.customers}</div><div class="label">Customers</div></div>
        <div class="card stat"><div class="value">${a.interactions.views}</div><div class="label">Product views</div></div>
        <div class="card stat"><div class="value">${pct(a.recommendation_share_of_views)}</div><div class="label">Views that came from recommendations</div></div>
        <div class="card stat"><div class="value">${pct(a.recommendation_share_of_saves)}</div><div class="label">Wishlist saves from recommendations</div></div>
      </div><br>
      <div class="grid grid-2">
        <div class="card"><h2>Where product views come from</h2>${sources.length ? sources.map(([s, v]) => `<div class="bar-line"><span>${esc(s.replace('_', ' '))}</span><div class="bar"><span data-w="${(v / maxS) * 100}"></span></div><span>${v}</span></div>`).join('') : emptyState('&#128202;', 'No views yet', 'Views are recorded when logged-in customers open a product.')}</div>
        <div class="card"><h2>Most wishlisted</h2><table class="data"><tbody>${list(a.top_wishlisted)}</tbody></table><br><h2>Most viewed</h2><table class="data"><tbody>${list(a.top_viewed)}</tbody></table></div>
      </div>`;
    applyWidths($('#tabBody'));
  }

  async function render() {
    shell();
    try { await ({ catalogue, models, analytics }[tab] || catalogue)(); }
    catch (ex) { $('#tabBody').innerHTML = emptyState('&#9888;', 'Could not load', ex.message); }
  }

  app.addEventListener('click', async (e) => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.tab) { tab = t.dataset.tab; history.replaceState(null, '', `/admin?tab=${tab}`); render(); }
    else if (t.id === 'newProduct') productForm();
    else if (t.dataset.edit) productForm(window._catItems[t.dataset.edit]);
    else if (t.dataset.cpage) { cat.page = Number(t.dataset.cpage); catalogue(); }
    else if (t.dataset.deactivate) { await api.del(`/api/admin/products/${t.dataset.deactivate}`).catch((ex) => toast(ex.message, 'error')); toast('Product removed from the shop'); catalogue(); }
    else if (t.dataset.restore) { await api.post(`/api/admin/products/${t.dataset.restore}/restore`).catch((ex) => toast(ex.message, 'error')); toast('Product restored'); catalogue(); }
    else if (t.id === 'retrain') {
      setBusy(t, true, 'Training... (a few seconds)');
      try { await api.post('/api/admin/ml/retrain'); toast('Models retrained'); models(); }
      catch (ex) { toast(ex.message, 'error'); setBusy(t, false); }
    }
  });
  render();
})();
