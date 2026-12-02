(async () => {
  await loadSession();
  renderHeader('');
  $('#app').innerHTML = `<div class="container section">${emptyState('&#129525;', 'Page not found', 'The page you are looking for does not exist.', '<a class="btn btn-primary" href="/shop">Browse the shop</a>')}</div>`;
})();
