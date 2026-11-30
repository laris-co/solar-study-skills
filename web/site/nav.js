// Public main menu: same origin, relative paths.
(() => {
  const here = location.pathname.split('/').filter(Boolean)[0] || '';
  const root = here ? '../' : './';
  const pages = [['3d', '3D บ้าน'], ['nasa', 'NASA vs จริง'], ['battery', 'แบต + แผง'], ['sim', 'จำลอง']];
  const nav = document.createElement('nav');
  nav.id = 'solar-nav'; nav.setAttribute('aria-label', 'Main menu');
  nav.innerHTML = `<a class="sn-brand" href="${root}"><svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg><span>Home solar</span></a>` + pages.map(([p, l]) =>
    `<a href="${root}${p}/"${here === p ? ' aria-current="page"' : ''}>${l}</a>`).join('');
  const css = document.createElement('link'); css.rel = 'stylesheet'; css.href = root + 'nav.css';
  document.head.append(css); document.body.append(nav);
})();
