async () => {
  await MathJax.startup.promise;
  await document.fonts.ready;
  const stats = {inline: 0, display: 0, strong: document.querySelectorAll('strong').length, errors: []};
  for (const el of document.querySelectorAll('span.math')) {
    const display = el.classList.contains('display');
    const tex = el.textContent.slice(2, -2);
    try {
      const node = await MathJax.tex2svgPromise(tex, {display});
      if (!node.querySelector('svg') || node.querySelector('[data-mml-node="merror"],[data-mjx-error]')) {
        throw Error('MathJax conversion failed');
      }
      el.replaceChildren(node);
      // A tall delimiter may use nested SVGs. Only count outer formula roots.
      if (el.querySelectorAll(':scope > mjx-container > svg').length !== 1 ||
          [...el.querySelectorAll('mjx-assistive-mml')].some(m => m.getClientRects().length)) {
        throw Error('公式有重复可见层');
      }
      el.setAttribute('aria-label', tex);
      stats[display ? 'display' : 'inline']++;
    } catch (e) {
      stats.errors.push(tex.slice(0, 60) + ' — ' + e.message);
    }
  }
  for (const node of document.querySelectorAll('p,li,th,td,h1,h2,h3')) {
    const clean = node.cloneNode(true);
    clean.querySelectorAll('code,pre,.math').forEach(n => n.remove());
    if (/\*\*|\\(?:frac|hat|vec|sum|mathbf|begin)\b/.test(clean.textContent)) {
      stats.errors.push('残留标记 ' + clean.textContent.slice(0, 60));
    }
  }
  for (const svg of document.querySelectorAll('.math > mjx-container > svg')) {
    const parent = svg.closest('td,th,p,li,h1,h2,h3') || svg.closest('section');
    const max = parent.clientWidth - (parent.matches('td,th') ? 18 : 2);
    const width = svg.getBoundingClientRect().width;
    if (width > max && max > 0) {
      const ratio = max / width;
      if (ratio < 0.79) stats.errors.push('公式过宽，请拆行 ' + svg.closest('.math').ariaLabel);
      svg.style.fontSize = ratio * 100 + '%';
    }
  }
  for (const s of document.querySelectorAll('section,table')) {
    if (s.scrollWidth > s.clientWidth + 3) stats.errors.push('内容超宽 ' + s.id);
  }
  return stats;
}
