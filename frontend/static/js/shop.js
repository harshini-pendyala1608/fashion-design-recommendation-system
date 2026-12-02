(async () => {
  await loadSession();
  renderHeader('shop');
  const app = $('#app');
  const MULTI = ['category_group', 'style', 'colour', 'occasion', 'season'];
  const LABELS = { category_group: 'Category', style: 'Style', colour: 'Colour', occasion: 'Occasion', season: 'Season' };
  const params = new URLSearchParams(location.search);
  const state = {
    q: params.get('q') || '', sort: params.get('sort') || 'newest', page: Number(params.get('page')) || 1,
    min_price: params.get('min_price') || '', max_price: params.get('max_price') || '',
    cluster_id: params.get('cluster_id') || '', edit: params.get('edit') || '',
  };
  MULTI.forEach((k) => { state[k] = params.getAll(k); });

  app.innerHTML = `
    <div class="container section">
      <div class="section-head"><div><h1 id="title">Shop</h1><p class="muted small" id="summary">Loading...</p></div></div>
      <div class="shop-layout">
        <aside><button class="btn btn-outline btn-sm filter-toggle" id="filterToggle">Show filters</button><div class="filters collapsed" id="filters"></div></aside>
        <section>
          <div class="toolbar">
            <div id="activeChips" class="row"></div><span class="spacer"></span>
            <label class="row small">Sort
              <select id="sort"><option value="newest">Newest</option><option value="price_asc">Price: low to high</option><option value="price_desc">Price: high to low</option><option value="name">Name</option></select>
            </label>
          </div>
          <div id="results">${skeletons(12)}</div>
          <div class="pager" id="pager"></div>
        </section>
      </div>
    </div>`;
  $('#sort').value = state.sort;
  $('#filterToggle').addEventListener('click', () => $('#filters').classList.toggle('collapsed'));

  function query() {
    const p = new URLSearchParams();
    if (state.q) p.set('q', state.q);
    MULTI.forEach((k) => state[k].forEach((v) => p.append(k, v)));
    ['min_price', 'max_price', 'cluster_id'].forEach((k) => { if (state[k] !== '') p.set(k, state[k]); });
    if (state.sort !== 'newest') p.set('sort', state.sort);
    if (state.page > 1) p.set('page', state.page);
    return p;
  }

  function renderFilters(facets) {
    const group = (k) => {
      if (k === 'colour') {
        return `<div class="filter-group"><h4>Colour</h4><div class="swatches">${facets.colour.map((f) => `
          <button class="swatch ${state.colour.includes(f.value) ? 'on' : ''}" data-toggle="colour" data-value="${esc(f.value)}" title="${esc(f.value)} (${f.count})" aria-label="${esc(f.value)}" data-bg="${esc(COLOUR_HEX[f.value] || '#ccc')}"></button>`).join('')}</div></div>`;
      }
      return `<div class="filter-group"><h4>${LABELS[k]}</h4>${facets[k].map((f) => `
        <label class="check"><input type="checkbox" data-toggle="${k}" data-value="${esc(f.value)}" ${state[k].includes(f.value) ? 'checked' : ''}> ${esc(f.value)} <span class="count">${f.count}</span></label>`).join('')}</div>`;
    };
    $('#filters').innerHTML = `
      ${MULTI.map(group).join('')}
      <div class="filter-group"><h4>Price (₹)</h4><div class="price-row">
        <input type="number" min="0" placeholder="Min" id="minPrice" value="${esc(state.min_price)}">
        <input type="number" min="0" placeholder="Max" id="maxPrice" value="${esc(state.max_price)}"></div>
        <button class="btn btn-sm btn-outline btn-block apply-price" id="applyPrice">Apply</button></div>
      <button class="btn btn-sm btn-outline" id="clearAll">Clear all filters</button>`;
    $$('[data-bg]', $('#filters')).forEach((b) => { b.style.background = b.dataset.bg; });
  }

  function renderChips() {
    const chips = [];
    if (state.q) chips.push(['q', state.q, `"${state.q}"`]);
    if (state.cluster_id) chips.push(['cluster_id', state.cluster_id, `Style edit: ${state.edit || state.cluster_id}`]);
    MULTI.forEach((k) => state[k].forEach((v) => chips.push([k, v, v])));
    if (state.min_price) chips.push(['min_price', '', `From ${inr(state.min_price)}`]);
    if (state.max_price) chips.push(['max_price', '', `Up to ${inr(state.max_price)}`]);
    $('#activeChips').innerHTML = chips.map(([k, v, l]) => `<button class="chip on" data-remove="${k}" data-value="${esc(v)}">${esc(l)} &times;</button>`).join('');
  }

  async function load() {
    history.replaceState(null, '', `/shop${query().toString() ? '?' + query() : ''}`);
    renderChips();
    $('#results').innerHTML = skeletons(12);
    try {
      const p = query(); p.set('page_size', 24);
      const data = await api.get(`/api/products?${p}`);
      renderFilters(data.facets);
      $('#title').textContent = state.edit ? state.edit : state.q ? `Results for "${state.q}"` : 'Shop';
      $('#summary').textContent = `${data.total} product${data.total === 1 ? '' : 's'}`;
      $('#results').innerHTML = data.items.length
        ? `<div class="grid grid-products">${data.items.map((it) => productCard(it, { src: state.cluster_id ? 'collection' : state.q ? 'search' : 'browse' })).join('')}</div>`
        : emptyState('&#128269;', 'No products match these filters', 'Try removing a filter or widening the price range.', '<button class="btn btn-outline" data-clear>Clear all filters</button>');
      const pages = data.pages;
      $('#pager').innerHTML = pages > 1 ? Array.from({ length: pages }, (_, i) => i + 1)
        .filter((n) => n === 1 || n === pages || Math.abs(n - state.page) <= 2)
        .map((n, i, arr) => `${i && n - arr[i - 1] > 1 ? '<span class="muted">...</span>' : ''}<button class="chip ${n === state.page ? 'on' : ''}" data-page="${n}">${n}</button>`).join('') : '';
    } catch (ex) {
      $('#results').innerHTML = emptyState('&#9888;', 'Could not load products', ex.message);
    }
  }

  app.addEventListener('change', (e) => {
    const t = e.target;
    if (t.id === 'sort') { state.sort = t.value; state.page = 1; load(); }
    if (t.dataset.toggle && t.type === 'checkbox') {
      const list = state[t.dataset.toggle];
      t.checked ? list.push(t.dataset.value) : list.splice(list.indexOf(t.dataset.value), 1);
      state.page = 1; load();
    }
  });
  app.addEventListener('click', (e) => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.classList.contains('swatch')) {
      const list = state.colour; const v = t.dataset.value;
      list.includes(v) ? list.splice(list.indexOf(v), 1) : list.push(v);
      state.page = 1; load();
    } else if (t.dataset.page) { state.page = Number(t.dataset.page); load(); window.scrollTo(0, 0); }
    else if (t.dataset.remove) {
      const k = t.dataset.remove;
      if (MULTI.includes(k)) state[k].splice(state[k].indexOf(t.dataset.value), 1);
      else { state[k] = ''; if (k === 'cluster_id') state.edit = ''; }
      state.page = 1; load();
    } else if (t.id === 'applyPrice') {
      const min = $('#minPrice').value, max = $('#maxPrice').value;
      if (min && max && Number(min) > Number(max)) { toast('Minimum price is higher than maximum.', 'error'); return; }
      state.min_price = min; state.max_price = max; state.page = 1; load();
    } else if (t.id === 'clearAll' || t.hasAttribute('data-clear')) {
      MULTI.forEach((k) => { state[k] = []; });
      Object.assign(state, { q: '', min_price: '', max_price: '', cluster_id: '', edit: '', page: 1 });
      load();
    }
  });
  load();
})();
