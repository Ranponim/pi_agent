/* 3GPP NEURAL ENGINE — Stitch-init.js
 * DEPLOY NEW NODE SSE streaming + minor UI glue.
 */

(function() {
  'use strict';

  function el(tag, attrs, ...children) {
    const e = document.createElement(tag);
    if (attrs) {
      for (const k in attrs) {
        if (k === 'class') e.className = attrs[k];
        else if (k === 'style') e.style.cssText = attrs[k];
        else if (k.startsWith('on') && typeof attrs[k] === 'function') {
          e.addEventListener(k.slice(2), attrs[k]);
        } else {
          e.setAttribute(k, attrs[k]);
        }
      }
    }
    for (const c of children.flat()) {
      if (c == null) continue;
      e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return e;
  }

  window.startDeploy = function() {
    const out = document.getElementById('deploy-output');
    if (!out) return;
    out.innerHTML = '';
    out.appendChild(el('div', {class: 'text-primary font-mono text-xs'}, '[client] connecting to /api/deploy/run ...'));

    const src = new EventSource('/api/deploy/run', {withCredentials: false});
    src.addEventListener('deploy-start', (ev) => appendLine(out, ev.data, 'text-primary'));
    src.addEventListener('message', (ev) => appendLine(out, ev.data, ''));
    src.addEventListener('deploy-end', (ev) => {
      appendLine(out, ev.data, 'text-on-surface font-semibold');
      src.close();
      out.appendChild(el('div', {class: 'text-tertiary font-mono text-xs mt-2'}, '[client] stream closed. Refresh dashboard to see new data.'));
    });
    src.addEventListener('error', (ev) => {
      appendLine(out, '[client-error] connection lost', 'text-error');
      src.close();
    });
  };

  function appendLine(out, html, extraClass) {
    const tmp = document.createElement('div');
    tmp.innerHTML = html;
    const div = tmp.firstElementChild || tmp;
    if (extraClass) div.className += ' ' + extraClass;
    out.appendChild(div);
    out.scrollTop = out.scrollHeight;
  }
})();
