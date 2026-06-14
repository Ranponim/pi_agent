// Cytoscape.js initialization for /graph/* — Stitch "Clinical Futurity" palette

(function() {
  const data = window.IMPACT_DATA;
  if (!data || !data.nodes || data.nodes.length === 0) {
    const el = document.getElementById('cy');
    if (el) el.innerHTML = '<p class="text-on-surface-variant p-4 font-mono text-xs">No impact data available.</p>';
    return;
  }

  const PALETTE = {
    spec:        '#00f0ff',
    section:     '#cf5cff',
    requirement: '#00fa64',
    concept:     '#dbfcff',
  };
  const TEXT       = '#d9dde7';
  const BORDER     = '#313540';
  const EDGE       = '#404756';
  const ACCENT     = '#00f0ff';
  const HALO       = '#0f131d';

  const cy = cytoscape({
    container: document.getElementById('cy'),
    elements: [
      ...data.nodes.map(n => ({ data: { id: n.id, label: n.label, type: n.type } })),
      ...data.edges.map(e => ({ data: { id: e.id, source: e.source, target: e.target, label: e.label } }))
    ],
    style: [
      {
        selector: 'node',
        style: {
          'background-color': function(ele) {
            return PALETTE[ele.data('type')] || BORDER;
          },
          'label': 'data(label)',
          'font-size': '10px',
          'text-valign': 'center',
          'text-halign': 'center',
          'text-wrap': 'wrap',
          'text-max-width': '80px',
          'width': '60px',
          'height': '40px',
          'shape': 'round-rectangle',
          'border-width': 1,
          'border-color': BORDER,
          'color': TEXT,
          'text-outline-color': HALO,
          'text-outline-width': 2,
          'font-family': 'JetBrains Mono, monospace'
        }
      },
      {
        selector: 'edge',
        style: {
          'curve-style': 'bezier',
          'target-arrow-shape': 'triangle',
          'line-color': EDGE,
          'target-arrow-color': EDGE,
          'width': 1.5,
          'opacity': 0.6,
          'label': 'data(label)',
          'font-size': '8px',
          'color': TEXT,
          'text-rotation': 'autorotate',
          'text-background-color': '#1a1f2c',
          'text-background-opacity': 0.85,
          'text-background-padding': '2px',
          'font-family': 'JetBrains Mono, monospace'
        }
      },
      {
        selector: 'node:selected',
        style: { 'border-width': 3, 'border-color': ACCENT, 'box-shadow': '0 0 15px rgba(0,240,255,0.3)' }
      },
      {
        selector: 'node:hover',
        style: { 'border-width': 2, 'border-color': ACCENT }
      }
    ],
    layout: {
      name: 'cose',
      animate: false,
      padding: 30,
      nodeRepulsion: function(node) { return 8000; },
      idealEdgeLength: function(edge) { return 100; },
      gravity: 0.3
    }
  });

  cy.on('tap', 'node', function(evt) {
    const node = evt.target;
    const info = document.getElementById('node-info');
    if (info) {
      info.innerHTML =
        '<div class="glass-card p-4 mt-3">' +
          '<div class="label-caps text-primary mb-1">Selected node</div>' +
          '<div class="font-mono text-base text-on-surface font-semibold">' + node.data('label') + '</div>' +
          '<div class="font-mono text-xs text-on-surface-variant mt-2">type: ' + node.data('type') + '</div>' +
          '<div class="font-mono text-xs text-on-surface-variant">id: ' + node.data('id') + '</div>' +
        '</div>';
    }
  });

  const stats = document.getElementById('cy-stats');
  if (stats) {
    stats.textContent = data.nodes.length + ' nodes, ' + data.edges.length + ' edges';
    stats.className = 'font-mono text-xs text-on-surface-variant';
  }
})();
