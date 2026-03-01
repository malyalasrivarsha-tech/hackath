/**
 * Curious George-style monkey mascot SVGs (moods + study room states).
 * Usage: Mascot.get('happy', { size: 120 }) etc.
 */
(function(global) {
    const brown = '#8B6914';
    const brownDark = '#6B4E0F';
    const brownLight = '#C49B2D';
    const face = '#F5DEB3';
    const white = '#fff';
    const black = '#1a1a1a';

    function baseMonkey(faceVariant, extraPaths) {
        const p = extraPaths || '';
        return `<svg class="mascot-svg" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <!-- ears -->
            <circle cx="18" cy="28" r="14" fill="${brown}"/>
            <circle cx="82" cy="28" r="14" fill="${brown}"/>
            <!-- head -->
            <circle cx="50" cy="48" r="32" fill="${brown}"/>
            <ellipse cx="50" cy="50" rx="26" ry="28" fill="${face}"/>
            ${faceVariant}
            ${p}
        </svg>`;
    }

    const faces = {
        happy: `<ellipse cx="38" cy="48" rx="5" ry="6" fill="${black}"/><ellipse cx="62" cy="48" rx="5" ry="6" fill="${black}"/>
            <path d="M 35 62 Q 50 72 65 62" stroke="${brownDark}" stroke-width="2" fill="none" stroke-linecap="round"/>`,
        sad: `<ellipse cx="38" cy="50" rx="4" ry="5" fill="${black}"/><ellipse cx="62" cy="50" rx="4" ry="5" fill="${black}"/>
            <path d="M 38 66 Q 50 58 62 66" stroke="${brownDark}" stroke-width="2" fill="none" stroke-linecap="round"/>`,
        gloomy: `<ellipse cx="38" cy="50" rx="3" ry="4" fill="${black}"/><ellipse cx="62" cy="50" rx="3" ry="4" fill="${black}"/>
            <line x1="32" y1="64" x2="68" y2="64" stroke="${brownDark}" stroke-width="2" stroke-linecap="round"/>`,
        crazy: `<ellipse cx="36" cy="46" rx="6" ry="7" fill="${black}"/><ellipse cx="64" cy="46" rx="6" ry="7" fill="${black}"/>
            <path d="M 30 62 Q 50 78 70 62" stroke="${brownDark}" stroke-width="2.5" fill="none" stroke-linecap="round"/>`,
        studying: `<ellipse cx="38" cy="48" rx="4" ry="5" fill="${black}"/><ellipse cx="62" cy="48" rx="4" ry="5" fill="${black}"/>
            <path d="M 40 62 Q 50 68 60 62" stroke="${brownDark}" stroke-width="1.5" fill="none"/>
            <!-- book -->
            <rect x="42" y="72" width="16" height="14" rx="1" fill="${white}" stroke="${brownDark}" stroke-width="1"/>
            <line x1="46" y1="78" x2="54" y2="78" stroke="${brownDark}" stroke-width="0.8"/>`,
        sleep: `<path d="M 38 48 Q 40 52 38 56" stroke="${brownDark}" stroke-width="2" fill="none"/>
            <path d="M 62 48 Q 64 52 62 56" stroke="${brownDark}" stroke-width="2" fill="none"/>
            <path d="M 40 64 Q 50 70 60 64" stroke="${brownDark}" stroke-width="1.5" fill="none"/>
            <!-- z z z -->
            <text x="72" y="35" font-size="8" fill="${brownDark}">z</text><text x="78" y="32" font-size="6" fill="${brownDark}">z</text>`,
        dnd: `<ellipse cx="38" cy="48" rx="4" ry="5" fill="${black}"/><ellipse cx="62" cy="48" rx="4" ry="5" fill="${black}"/>
            <path d="M 38 62 Q 50 68 62 62" stroke="${brownDark}" stroke-width="1.5" fill="none"/>
            <!-- hand / stop gesture -->
            <circle cx="50" cy="78" r="8" fill="${face}" stroke="${brownDark}" stroke-width="1"/>
            <line x1="50" y1="72" x2="50" y2="84" stroke="${brownDark}" stroke-width="2" stroke-linecap="round"/>
            <line x1="44" y1="78" x2="56" y2="78" stroke="${brownDark}" stroke-width="2" stroke-linecap="round"/>`
    };

    function get(mode, opts) {
        const size = (opts && opts.size) || 120;
        const cls = (opts && opts.className) || '';
        const faceVariant = faces[mode] || faces.happy;
        const html = baseMonkey(faceVariant);
        const div = document.createElement('div');
        div.className = 'mascot-wrap ' + (cls ? cls : '');
        div.setAttribute('data-mascot', mode);
        div.style.width = size + 'px';
        div.style.height = size + 'px';
        div.innerHTML = html;
        const svg = div.querySelector('.mascot-svg');
        if (svg) svg.setAttribute('width', '100%');
        if (svg) svg.setAttribute('height', '100%');
        return div;
    }

    function getInnerHTML(mode, opts) {
        const size = (opts && opts.size) || 120;
        const faceVariant = faces[mode] || faces.happy;
        const svg = baseMonkey(faceVariant)
            .replace('class="mascot-svg"', 'class="mascot-svg" width="100%" height="100%"');
        return '<div class="mascot-wrap' + (opts && opts.className ? ' ' + opts.className : '') + '" data-mascot="' + (mode || 'happy') + '" style="width:' + size + 'px;height:' + size + 'px">' + svg + '</div>';
    }

    global.Mascot = { get: get, getInnerHTML: getInnerHTML, faces: Object.keys(faces) };
})(typeof window !== 'undefined' ? window : this);
