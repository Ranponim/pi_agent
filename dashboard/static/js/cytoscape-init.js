// Cytoscape.js initialization for /graph/impact
// Loads graph data from window.IMPACT_DATA and renders force-directed visualization.

(function() {
  const data = window.IMPACT_DATA;
  if (!data || !data.nodes || data.nodes.length === 0) {
    document.getElementById('cy').innerHTML = '<p class="text-gray-500 p-4">No impact data available.</p>';
    return;
  }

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
            const colors = { spec: '#1a73e8', section: '#34a853', requirement: '#ea4335', concept: '#fbbc04' };
            return colors[ele.data('type')] || '#888';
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
          'border-color': '#202124',
          'color': '#202124'
        }
      },
      {
        selector: 'edge',
        style: {
          'curve-style': 'bezier',
          'target-arrow-shape': 'triangle',
          'line-color': '#5f6368',
          'target-arrow-color': '#5f6368',
          'width': 1.5,
          'opacity': 0.6,
          'label': 'data(label)',
          'font-size': '8px',
          'color': '#5f6368',
          'text-rotation': 'autorotate',
          'text-background-color': '#fff',
          'text-background-opacity': 0.8,
          'text-background-padding': '2px'
        }
      },
      {
        selector: 'node:selected',
        style: { 'border-width': 3, 'border-color': '#1a73e8' }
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
    document.getElementById('node-info').innerHTML =
      '<strong>' + node.data('label') + '</strong><br>' +
      '<span class="text-xs text-gray-500">type: ' + node.data('type') + '</span><br>' +
      '<span class="text-xs text-gray-500">id: ' + node.data('id') + '</span>';
  });

  document.getElementById('cy-stats').textContent =
    data.nodes.length + ' nodes, ' + data.edges.length + ' edges';
})();
