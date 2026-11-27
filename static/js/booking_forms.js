/* Booking forms: card pickers, duration presets, filters and live summary. */
(function () {
    'use strict';

    function $(sel, root) { return (root || document).querySelector(sel); }
    function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

    function formatTime(value) {
        if (!value) return '';
        var parts = value.split(':');
        var h = parseInt(parts[0], 10);
        var m = parts[1] || '00';
        var suffix = h >= 12 ? 'PM' : 'AM';
        h = h % 12 || 12;
        return h + ':' + m + ' ' + suffix;
    }

    function formatDate(value) {
        if (!value) return '';
        var d = new Date(value + 'T00:00:00');
        if (isNaN(d)) return value;
        return d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
    }

    function minutesBetween(start, end) {
        if (!start || !end) return null;
        var s = start.split(':'), e = end.split(':');
        return (parseInt(e[0], 10) * 60 + parseInt(e[1], 10)) - (parseInt(s[0], 10) * 60 + parseInt(s[1], 10));
    }

    function formatDuration(mins) {
        if (mins === null || isNaN(mins)) return '';
        if (mins <= 0) return 'Invalid range';
        var h = Math.floor(mins / 60), m = mins % 60;
        return (h ? h + ' hr' + (h > 1 ? 's' : '') : '') + (h && m ? ' ' : '') + (m ? m + ' min' : '');
    }

    function addMinutes(time, mins) {
        var p = time.split(':');
        var total = parseInt(p[0], 10) * 60 + parseInt(p[1], 10) + mins;
        total = Math.min(total, 23 * 60 + 59);
        var h = Math.floor(total / 60), m = total % 60;
        return (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m;
    }

    /* ---------- Radio card pickers ---------- */
    function initPickers() {
        $$('[data-bk-pick]').forEach(function (group) {
            var sync = function () {
                $$('label', group).forEach(function (label) {
                    var input = $('input[type="radio"]', label);
                    if (input) label.classList.toggle('is-selected', input.checked);
                });
            };
            group.addEventListener('change', function () { sync(); updateSummary(); });
            sync();
        });
    }

    /* ---------- Duration presets ---------- */
    function initDurations() {
        $$('[data-bk-durations]').forEach(function (wrap) {
            var start = document.getElementById(wrap.dataset.start);
            var end = document.getElementById(wrap.dataset.end);
            if (!start || !end) return;

            var chips = $$('[data-minutes]', wrap);
            var markActive = function () {
                var diff = minutesBetween(start.value, end.value);
                chips.forEach(function (c) { c.classList.toggle('is-active', parseInt(c.dataset.minutes, 10) === diff); });
            };

            chips.forEach(function (chip) {
                chip.addEventListener('click', function () {
                    if (!start.value) {
                        var now = new Date();
                        var mins = Math.ceil((now.getHours() * 60 + now.getMinutes()) / 30) * 30;
                        start.value = addMinutes('00:00', mins);
                    }
                    end.value = addMinutes(start.value, parseInt(chip.dataset.minutes, 10));
                    end.dispatchEvent(new Event('input', { bubbles: true }));
                    markActive();
                });
            });
            start.addEventListener('input', markActive);
            end.addEventListener('input', markActive);
            markActive();
        });
    }

    /* ---------- Computer search & filter ---------- */
    function initComputerFilter() {
        var grid = $('[data-bk-pc-grid]');
        if (!grid) return;
        var search = $('[data-bk-search]');
        var chips = $$('[data-bk-filter]');
        var empty = $('[data-bk-empty]', grid);
        var active = 'all';

        var apply = function () {
            var q = (search && search.value || '').trim().toLowerCase();
            var shown = 0;
            $$('.bk-pc', grid).forEach(function (tile) {
                var matchesFilter = active === 'all' || tile.dataset.status === active ||
                    (active === 'inuse' && tile.dataset.inuse === '1');
                var matchesSearch = !q || tile.dataset.search.indexOf(q) !== -1;
                var visible = matchesFilter && matchesSearch;
                tile.style.display = visible ? '' : 'none';
                if (visible) shown++;
            });
            if (empty) empty.style.display = shown ? 'none' : '';
        };

        var tiles = $$('.bk-pc', grid);
        chips.forEach(function (chip) {
            var countEl = $('.bk-chip__count', chip);
            if (countEl) {
                var f = chip.dataset.bkFilter;
                countEl.textContent = tiles.filter(function (t) {
                    return f === 'all' || t.dataset.status === f || (f === 'inuse' && t.dataset.inuse === '1');
                }).length;
            }
            chip.addEventListener('click', function () {
                active = chip.dataset.bkFilter;
                chips.forEach(function (c) { c.classList.toggle('is-active', c === chip); });
                apply();
            });
        });
        if (search) search.addEventListener('input', apply);
        apply();
    }

    /* ---------- Live summary ---------- */
    function updateSummary() {
        $$('[data-bk-summary]').forEach(function (out) {
            var kind = out.dataset.bkSummary;
            var text = '';

            if (kind === 'radio') {
                var checked = $('input[name="' + out.dataset.name + '"]:checked');
                if (checked) {
                    var label = checked.closest('label');
                    text = (label && label.dataset.label) || checked.value;
                }
            } else if (kind === 'date') {
                var d = document.getElementById(out.dataset.source);
                text = d ? formatDate(d.value) : '';
            } else if (kind === 'text') {
                var t = document.getElementById(out.dataset.source);
                text = t ? t.value.trim() : '';
            } else if (kind === 'timerange') {
                var s = document.getElementById(out.dataset.start);
                var e = document.getElementById(out.dataset.end);
                if (s && e && s.value) {
                    text = formatTime(s.value) + (e.value ? ' – ' + formatTime(e.value) : '');
                }
            } else if (kind === 'duration') {
                var s2 = document.getElementById(out.dataset.start);
                var e2 = document.getElementById(out.dataset.end);
                text = s2 && e2 ? formatDuration(minutesBetween(s2.value, e2.value)) : '';
            } else if (kind === 'daterange') {
                var a = document.getElementById(out.dataset.start);
                var b = document.getElementById(out.dataset.end);
                if (a && a.value) text = formatDate(a.value) + (b && b.value ? ' → ' + formatDate(b.value) : '');
            }

            out.textContent = text || out.dataset.placeholder || '—';
            out.classList.toggle('is-empty', !text);
        });
    }

    function initSummary() {
        document.addEventListener('input', updateSummary);
        document.addEventListener('change', updateSummary);
        updateSummary();
    }

    /* ---------- Prevent double submit ---------- */
    function initSubmit() {
        $$('form[data-bk-form]').forEach(function (form) {
            form.addEventListener('submit', function () {
                var btn = $('[type="submit"]', form);
                if (btn) {
                    btn.disabled = true;
                    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting…';
                }
            });
        });
    }

    /* ---------- Disallow past dates ---------- */
    function initMinDates() {
        $$('[data-bk-min-today]').forEach(function (wrap) {
            $$('input[type="date"]', wrap).forEach(function (input) {
                if (!input.min) input.min = wrap.dataset.bkMinToday;
            });
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        initMinDates();
        initPickers();
        initDurations();
        initComputerFilter();
        initSummary();
        initSubmit();
    });
})();
