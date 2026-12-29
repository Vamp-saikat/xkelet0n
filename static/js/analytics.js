/* ADMIN › ANALYTICS — draws the five charts from the numbers in <script id="analyticsData">.
   Colours come from the --series-* variables in static/css/analytics.css. */
(() => {
    const el = document.getElementById('analyticsData');
    if (!el || !window.Chart) return;
    const r = JSON.parse(el.textContent);
    const root = document.querySelector('.viz-root');
    const css = n => getComputedStyle(root).getPropertyValue(n).trim();
    const C = { s1: css('--series-1'), s2: css('--series-2'), text: css('--text-secondary'),
                ink: css('--text-primary'), grid: css('--grid'), surface: css('--surface-1') };

    Chart.defaults.font.family = 'system-ui, -apple-system, "Segoe UI", sans-serif';
    Chart.defaults.font.size = 11;
    Chart.defaults.color = C.text;

    const fmtMin = v => v >= 60 ? `${Math.floor(v / 60)}h ${Math.round(v % 60)}m` : `${v} min`;
    const base = (unit, opts = {}) => ({
        responsive: true, maintainAspectRatio: false, animation: { duration: 400 },
        interaction: { mode: 'index', intersect: false },            // hover anywhere on a day → its tooltip
        plugins: {
            legend: { display: !!opts.legend, position: 'top', align: 'start',
                      labels: { boxWidth: 10, boxHeight: 10, useBorderRadius: true, borderRadius: 2, color: C.ink } },
            tooltip: { backgroundColor: '#2b2623', padding: 10, cornerRadius: 8, boxPadding: 4,
                       callbacks: { label: c => ` ${c.dataset.label}: ${unit === 'min' ? fmtMin(c.parsed.y) : c.parsed.y}` } },
        },
        scales: {
            x: { stacked: !!opts.stacked, grid: { display: false }, border: { color: C.grid },
                 ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: window.innerWidth < 600 ? 5 : 10 } },
            y: { stacked: !!opts.stacked, beginAtZero: true, grid: { color: C.grid }, border: { display: false },
                 ticks: { precision: unit === 'min' ? undefined : 0, maxTicksLimit: 5 } },
        },
    });
    const line = (label, data, color) => ({ type: 'line', label, data, borderColor: color, backgroundColor: color,
        borderWidth: 2, tension: .3, cubicInterpolationMode: 'monotone', pointRadius: r.days <= 7 ? 4 : 0, pointHoverRadius: 5,
        pointBackgroundColor: color, pointBorderColor: C.surface, pointBorderWidth: 2 });
    const bar = (label, data, color) => ({ type: 'bar', label, data, backgroundColor: color, borderColor: C.surface,
        borderWidth: { top: 2, left: 0, right: 0, bottom: 0 }, borderRadius: 4, borderSkipped: 'bottom',
        maxBarThickness: 22, categoryPercentage: .8, barPercentage: .9 });

    const make = (id, datasets, unit, opts) => {
        const c = document.getElementById(id);
        if (c) new Chart(c, { data: { labels: r.labels, datasets }, options: base(unit, opts) });
    };
    make('chVisitors', [line('Visitors', r.visitors, C.s1)], 'n');
    make('chNew', [bar('New', r.new, C.s1), bar('Returning', r.returning, C.s2)], 'n', { legend: true, stacked: true });
    make('chGrowth', [line('Total visitors', r.growth, C.s1)], 'n');
    make('chMinutes', [bar('Time on site', r.minutes, C.s1)], 'min');
    make('chAvg', [line('Avg per visitor', r.avg_minutes, C.s1)], 'min');
})();
