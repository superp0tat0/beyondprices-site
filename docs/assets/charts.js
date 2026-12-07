// Beyond Prices — performance charts.
// Reads data/performance.json ({ fx: {dates, series:[{name, values}]}, equity: {...} },
// values indexed to 100) and draws each .chart element on the page:
//   <div class="chart" id="fx"> with optional #legend-fx and #readout-fx beside it.
// The lines draw themselves from left to right the first time the chart scrolls into view;
// moving the pointer (or the arrow keys) over a chart reads out the values at that date.
(function () {
  var COLORS = ['#1F4D3A', '#B08A3E'];
  var GRID = '#E4DDCD';
  var DURATION = 2600;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var charts = Array.prototype.slice.call(document.querySelectorAll('.chart'));
  if (!charts.length) return;
  var base = document.body.getAttribute('data-base') || '';

  fetch(base + 'data/performance.json')
    .then(function (r) { if (!r.ok) throw new Error('Data unavailable'); return r.json(); })
    .then(function (data) {
      charts.forEach(function (root) {
        var key = root.getAttribute('data-key') || root.id;
        if (data[key]) build(root, key, data[key]);
      });
    })
    .catch(function () {
      document.querySelectorAll('.readout').forEach(function (e) {
        e.textContent = 'Chart data could not load. Please refresh the page.';
      });
    });

  function build(root, key, o) {
    var compact = root.hasAttribute('data-compact');
    var W = 1000, H = compact ? 360 : 410, L = 55, R = 25, T = 25, B = 45;
    var series = o.series.map(function (s) {
      return { name: s.name, values: s.values.map(function (v) { return v - 100; }) };
    });
    var ts = o.dates.map(function (d) { return Date.parse(d + 'T00:00:00Z'); });
    var t0 = ts[0], t1 = ts[ts.length - 1];
    var all = [];
    series.forEach(function (s) { all = all.concat(s.values); });
    var lo = key === 'equity' ? -5 : Math.floor(Math.min.apply(null, all) / 50) * 50;
    var hi = Math.ceil(Math.max.apply(null, all) / 50) * 50;
    var x = function (t) { return L + (t - t0) / (t1 - t0) * (W - L - R); };
    var y = function (v) { return H - B - (v - lo) / (hi - lo) * (H - T - B); };
    var uid = root.id || key;
    // The FX record starts with one early observation, then a gap: draw that span dashed.
    var first = key === 'fx' ? 1 : 0;

    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' +
      (key === 'fx' ? 'FX' : 'Equity') + ' cumulative return percentage, starting at 0%">' +
      '<title>Cumulative portfolio return (%)</title><defs>' +
      '<clipPath id="plot-' + uid + '"><rect x="' + L + '" y="' + T + '" width="' + (W - L - R) + '" height="' + (H - T - B) + '"/></clipPath>' +
      '<clipPath id="rev-' + uid + '"><rect class="rev" x="0" y="0" width="' + W + '" height="' + H + '"/></clipPath></defs>';
    for (var i = 0; i <= 5; i++) {
      var v = lo + (hi - lo) * i / 5;
      svg += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '" stroke="' + (i ? GRID : '#1C1B19') + '"/>' +
        '<text x="' + (L - 9) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + v.toFixed(0) + '%</text>';
    }
    for (var k = 0; k <= 4; k++) {
      var t = t0 + (t1 - t0) * k / 4;
      svg += '<text x="' + x(t) + '" y="' + (H - 12) + '" text-anchor="' + (k === 0 ? 'start' : k === 4 ? 'end' : 'middle') + '">' +
        new Date(t).toISOString().slice(0, 7) + '</text>';
    }
    svg += '<g clip-path="url(#rev-' + uid + ')">';
    series.forEach(function (s, j) {
      var c = COLORS[j % COLORS.length];
      if (first) {
        svg += '<path d="M' + x(ts[0]) + ',' + y(s.values[0]) + 'L' + x(ts[1]) + ',' + y(s.values[1]) +
          '" fill="none" stroke="' + c + '" stroke-width="2" stroke-dasharray="5 6"/>';
      }
      var d = s.values.slice(first).map(function (val, n) {
        return (n ? 'L' : 'M') + x(ts[n + first]).toFixed(2) + ',' + y(val).toFixed(2);
      }).join(' ');
      svg += '<path d="' + d + '" fill="none" stroke="' + c + '" stroke-width="2.3" stroke-linejoin="round" clip-path="url(#plot-' + uid + ')"/>';
    });
    svg += '</g>';
    series.forEach(function (s, j) {
      var c = COLORS[j % COLORS.length];
      svg += '<circle class="ring" data-s="' + j + '" r="5" fill="' + c + '"/><circle class="dot" data-s="' + j + '" r="5" fill="' + c + '"/>';
    });
    svg += '<line class="cursor" y1="' + T + '" y2="' + (H - B) + '" stroke="#777568" stroke-dasharray="3 4" visibility="hidden"/></svg>';
    root.innerHTML = svg;

    var legend = document.getElementById('legend-' + uid);
    if (legend) {
      legend.innerHTML = series.map(function (s, j) {
        return '<span><i class="swatch" style="background:' + COLORS[j % COLORS.length] + '"></i>' + s.name + '</span>';
      }).join('');
    }
    var read = document.getElementById('readout-' + uid);
    var figure = document.querySelector('[data-multiple-for="' + uid + '"]');
    var rev = root.querySelector('.rev');
    var dots = root.querySelectorAll('.dot'), rings = root.querySelectorAll('.ring');
    var cursor = root.querySelector('.cursor');
    // The headline multiple follows the last series (the more conservative one when there are two).
    var headline = series[series.length - 1].values;

    function indexAt(t) {
      var a = 0, b = ts.length - 1;
      while (a < b) { var m = Math.floor((a + b) / 2); if (ts[m] < t) a = m + 1; else b = m; }
      if (a > 0 && Math.abs(ts[a - 1] - t) < Math.abs(ts[a] - t)) a--;
      return a;
    }
    // Position of the line "head" at time t: the last observation at or before t,
    // and how far t sits towards the next one (so the head glides across gaps in the data).
    function headAt(t) {
      var a = 0, b = ts.length - 1;
      while (a < b) { var m = Math.ceil((a + b) / 2); if (ts[m] <= t) a = m; else b = m - 1; }
      var f = a < ts.length - 1 ? (t - ts[a]) / (ts[a + 1] - ts[a]) : 0;
      return { i: a, f: Math.max(0, Math.min(1, f)) };
    }
    function valueAt(values, h) {
      var next = values[Math.min(h.i + 1, values.length - 1)];
      return values[h.i] + (next - values[h.i]) * h.f;
    }
    function frame(p) {
      var t = p >= 1 ? t1 : t0 + (t1 - t0) * p;
      var h = headAt(t);
      rev.setAttribute('width', p >= 1 ? W : x(t));
      [dots, rings].forEach(function (nodes) {
        for (var n = 0; n < nodes.length; n++) {
          var s = series[+nodes[n].getAttribute('data-s')];
          nodes[n].setAttribute('cx', x(t));
          nodes[n].setAttribute('cy', y(valueAt(s.values, h)));
        }
      });
      if (figure) figure.textContent = (1 + valueAt(headline, h) / 100).toFixed(1) + '\u00d7';
    }

    var index = ts.length - 1;
    function show(i) {
      index = Math.max(0, Math.min(ts.length - 1, i));
      cursor.setAttribute('visibility', 'visible');
      cursor.setAttribute('x1', x(ts[index])); cursor.setAttribute('x2', x(ts[index]));
      if (read) {
        read.textContent = o.dates[index] + ' · ' + series.map(function (s) {
          return s.name + ': ' + s.values[index].toFixed(2) + '%';
        }).join(' · ');
      }
    }
    root.addEventListener('pointermove', function (e) {
      var box = root.getBoundingClientRect();
      var t = t0 + ((e.clientX - box.left) / box.width * W - L) / (W - L - R) * (t1 - t0);
      show(indexAt(t));
    });
    root.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        show(index + (e.key === 'ArrowLeft' ? -1 : 1));
      }
    });

    function finish() { frame(1); root.classList.add('done'); show(ts.length - 1); }
    function play() {
      var start = null;
      function tick(now) {
        if (start === null) start = now;
        var k = Math.min(1, (now - start) / DURATION);
        var eased = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        if (k < 1) { frame(eased); requestAnimationFrame(tick); } else finish();
      }
      requestAnimationFrame(tick);
    }

    if (reduce || !('IntersectionObserver' in window)) { finish(); return; }
    frame(0);
    var io = new IntersectionObserver(function (entries) {
      if (entries.some(function (e) { return e.isIntersecting; })) { io.disconnect(); play(); }
    }, { threshold: 0.3 });
    io.observe(root);
  }
})();
