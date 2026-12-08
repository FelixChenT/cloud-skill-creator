/*
 * marp-um tier-3 viewer: the page engine.py writes when node is missing.
 *
 * The page holds the deck Markdown and the theme (base64, so no text can end
 * a <script> early) and the engine bundle (window.MarpUM). On open this script
 *   1. renders the deck with the options every tier uses (MarpUM.render),
 *   2. applies what tiers 1-2 apply at build time: hidden table captions and
 *      header scopes, links that leave the page in a new tab, the TeX source as the
 *      aria-label of each formula,
 *   3. starts marp-core's browser helpers (MarpUM.browser: auto-scaling of
 *      code and headings, the Safari SVG polyfill), and
 *   4. runs the viewer: arrow keys, Page Up/Down, Space, Home/End, click,
 *      swipe, #N deep links (1-based), o = overview, f = full screen, and a
 *      toolbar with labeled buttons.
 *
 * "Save rendered copy" downloads the rendered page without the engine or the
 * toolbar, for Canvas, which reads files statically. In that copy this script
 * finds the slides already rendered and only runs the viewer; marp-core's own
 * browser script, part of the rendered slides, starts the auto-scaling. With
 * JavaScript off, the page's <noscript> style shows every slide in a column.
 *
 * The review page (make_review.py) loads this script too, for its fixes only:
 * with no #mu-deck on the page it starts nothing and offers
 * window.MarpUMViewer.afterRender(root, math).
 */
(function () {
  'use strict'

  const deck = document.getElementById('mu-deck')
  const status = document.getElementById('mu-status')
  const IDLE_MS = 2500
  const SWIPE_PX = 50
  const SR_ONLY = 'position:absolute;width:1px;height:1px;margin:-1px;padding:0;border:0;' +
    'overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap'
  const ICONS = {
    prev: '<path d="M15 5l-7 7 7 7"/>',
    next: '<path d="M9 5l7 7-7 7"/>',
    overview: '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/>' +
      '<rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
    fullscreen: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  }

  let slides = []
  let current = 0
  let idleTimer = 0

  // ---- rendering -----------------------------------------------------------

  function decode(id) {
    const text = atob(document.getElementById(id).textContent.trim())
    return new TextDecoder().decode(Uint8Array.from(text, (c) => c.charCodeAt(0)))
  }

  const nextFrame = () => new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve)))

  // TeX as readable text, for table captions: a port of a11y_math.tex_plain,
  // so a table gets the same caption in every tier.
  const GREEK = {
    alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', epsilon: 'ε', varepsilon: 'ε', zeta: 'ζ', eta: 'η',
    theta: 'θ', vartheta: 'ϑ', iota: 'ι', kappa: 'κ', lambda: 'λ', mu: 'μ', nu: 'ν', xi: 'ξ', pi: 'π',
    rho: 'ρ', sigma: 'σ', tau: 'τ', upsilon: 'υ', phi: 'φ', varphi: 'φ', chi: 'χ', psi: 'ψ', omega: 'ω',
    Gamma: 'Γ', Delta: 'Δ', Theta: 'Θ', Lambda: 'Λ', Xi: 'Ξ', Pi: 'Π', Sigma: 'Σ', Phi: 'Φ', Psi: 'Ψ',
    Omega: 'Ω',
  }
  const SYMBOLS = {
    times: '×', cdot: '·', le: '≤', leq: '≤', ge: '≥', geq: '≥', ne: '≠', neq: '≠', approx: '≈',
    sim: '~', pm: '±', infty: '∞', to: '→', rightarrow: '→', xrightarrow: '→', leftarrow: '←',
    Rightarrow: '⇒', in: '∈', sum: '∑', prod: '∏', int: '∫', partial: '∂', sqrt: '√', top: '⊤',
    mid: '|', ldots: '…', cdots: '…', dots: '…', propto: '∝', equiv: '≡', quad: ' ', qquad: ' ',
  }
  // Commands that only style or size what follows.
  const DROP = new Set(('left right big Big bigg Bigg bigl bigr Bigl Bigr displaystyle textstyle limits ' +
    'nolimits mathrm mathbf mathit mathsf mathtt mathcal mathbb mathfrak boldsymbol bm operatorname ' +
    'text textrm textbf textit mbox hat widehat bar overline tilde widetilde vec dot ddot').split(' '))
  const FRAC = /\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}/

  function texPlain(tex) {
    tex = tex.replace(/\\(?:begin|end)\s*\{[^{}]*\}/g, ' ')
    while (FRAC.test(tex)) tex = tex.replace(new RegExp(FRAC.source, 'g'), '$1/$2')
    const token = /\\([A-Za-z]+)|\\([\s\S])|([{}&])|(~)|([\s\S])/g
    let out = ''
    let m
    while ((m = token.exec(tex))) {
      const [, name, escaped, , tilde, char] = m
      if (name) {
        let word = GREEK[name] || SYMBOLS[name]
        if (word === undefined && !DROP.has(name)) {
          const follows = tex.slice(token.lastIndex, token.lastIndex + 1)
          word = name + (/^[\p{L}\p{N}{]$/u.test(follows) ? ' ' : '')
        }
        out += word || ''
      } else if (escaped !== undefined) {
        out += ',:; \\'.includes(escaped) ? ' ' : escaped === '!' ? '' : escaped
      } else if (tilde) {
        out += ' '
      } else if (char) {
        out += char
      }
    }
    return out.replace(/\s+/g, ' ').trim()
  }

  // A heading's text with each formula as readable text (from its aria-label).
  function headingText(h) {
    const copy = h.cloneNode(true)
    copy.querySelectorAll('mjx-container').forEach((box) => {
      const svg = box.querySelector('svg')
      const label = svg ? svg.getAttribute('aria-label') : null
      box.replaceWith(document.createTextNode(label ? texPlain(label) : ''))
    })
    return copy.textContent.trim()
  }

  // The nearest heading above the table on its slide.
  function headingBefore(table) {
    const headings = table.closest('section').querySelectorAll('h1, h2, h3, h4, h5, h6')
    let found = ''
    headings.forEach((h) => {
      if (h.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING) found = headingText(h)
    })
    return found
  }

  // The fixes tiers 1-2 apply at build time (a11y_math, a11y_tables, links_new_tab),
  // to the slides rendered into root.
  function afterRender(root, math) {
    // MarpUM.render lists each formula's TeX in page order; a different count
    // means the order cannot be trusted, so no label is better than a wrong one.
    // Labels first: table captions read them.
    const boxes = root.querySelectorAll('mjx-container')
    if (boxes.length === math.length) {
      boxes.forEach((box, i) => {
        const svg = box.querySelector('svg')
        if (svg) svg.setAttribute('aria-label', math[i].trim())
      })
    }
    root.querySelectorAll('section table').forEach((table, i) => {
      if (!table.querySelector('caption')) {
        const caption = document.createElement('caption')
        caption.textContent = headingBefore(table) || `Table ${i + 1}`
        caption.setAttribute('style', SR_ONLY)
        table.prepend(caption)
      }
      table.querySelectorAll('thead th').forEach((th) => th.setAttribute('scope', 'col'))
      table.querySelectorAll('tbody th').forEach((th) => th.setAttribute('scope', 'row'))
    })
    // Every link that leaves the page opens in a new tab, as links_new_tab.py does.
    root.querySelectorAll('a[href]').forEach((a) => {
      if (/^(#|javascript:|mailto:)/i.test(a.getAttribute('href').trim())) return
      a.setAttribute('target', '_blank')
      if (!a.hasAttribute('rel')) a.setAttribute('rel', 'noopener noreferrer')
    })
  }

  async function renderDeck() {
    const markdown = decode('mu-markdown')
    const pages = markdown.split(/\n---[ \t]*\n/).length - 1 // about one per slide break
    status.querySelector('p').textContent = `Rendering ${pages} slides with their math...`
    await nextFrame() // let the message paint before the long render
    const start = performance.now()
    const result = window.MarpUM.render(markdown, decode('mu-theme'))
    const style = document.createElement('style')
    style.textContent = result.css
    document.head.appendChild(style)
    deck.innerHTML = result.html
    afterRender(deck, result.math)
    window.MarpUM.browser(document)
    if (result.meta.title) document.title = result.meta.title
    document.documentElement.lang = result.meta.lang
    document.querySelectorAll('[data-mu-engine]').forEach((node) => node.remove())
    document.documentElement.dataset.muRenderMs = String(Math.round(performance.now() - start))
  }

  // ---- viewer --------------------------------------------------------------

  const icon = (paths) => '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false" ' +
    `fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`

  function toolbar() {
    const bar = document.createElement('nav')
    bar.className = 'mu-toolbar'
    bar.setAttribute('aria-label', 'Slide controls')
    bar.innerHTML =
      `<button type="button" data-mu="prev" aria-label="Previous slide" title="Previous slide (Left arrow)">${icon(ICONS.prev)}</button>` +
      '<span class="mu-counter" aria-live="polite"></span>' +
      `<button type="button" data-mu="next" aria-label="Next slide" title="Next slide (Right arrow)">${icon(ICONS.next)}</button>` +
      `<button type="button" data-mu="overview" aria-label="Overview of all slides" aria-pressed="false" title="Overview (o)">${icon(ICONS.overview)}</button>` +
      `<button type="button" data-mu="fullscreen" aria-label="Full screen" aria-pressed="false" title="Full screen (f)">${icon(ICONS.fullscreen)}</button>` +
      '<button type="button" data-mu="save" title="Download this page as rendered, for posting to Canvas">Save rendered copy</button>'
    document.body.appendChild(bar)
    return bar
  }

  const button = (name) => document.querySelector(`.mu-toolbar [data-mu="${name}"]`)
  const inOverview = () => document.body.classList.contains('mu-overview')

  function go(index) {
    current = Math.max(0, Math.min(slides.length - 1, index))
    slides.forEach((svg, i) => svg.classList.toggle('mu-active', i === current))
    document.querySelector('.mu-counter').textContent = `${current + 1} / ${slides.length}`
    button('prev').disabled = current === 0
    button('next').disabled = current === slides.length - 1
    if (location.hash !== `#${current + 1}`) {
      try {
        history.replaceState(null, '', `#${current + 1}`)
      } catch (e) {
        // some file:// contexts refuse history changes; the hash is a convenience
      }
    }
  }

  function slideFromHash() {
    const m = location.hash.match(/^#(\d+)$/)
    return m ? Number(m[1]) - 1 : null
  }

  function setOverview(on) {
    document.body.classList.toggle('mu-overview', on)
    button('overview').setAttribute('aria-pressed', String(on))
    slides.forEach((svg) => (on ? svg.setAttribute('tabindex', '0') : svg.removeAttribute('tabindex')))
    if (on) slides[current].focus({ preventScroll: true })
    if (on) slides[current].scrollIntoView({ block: 'center' })
  }

  const fullscreenElement = () => document.fullscreenElement || document.webkitFullscreenElement

  function toggleFullscreen() {
    const root = document.documentElement
    if (fullscreenElement()) (document.exitFullscreen || document.webkitExitFullscreen).call(document)
    else (root.requestFullscreen || root.webkitRequestFullscreen).call(root)
  }

  // The copy holds the rendered slides only: no engine, and none of this
  // session's viewer state (toolbar, current slide, overview focus, timings),
  // which this script builds again when the copy is opened.
  function saveCopy() {
    const root = document.documentElement.cloneNode(true)
    root.querySelectorAll('[data-mu-engine], .mu-toolbar').forEach((node) => node.remove())
    root.querySelector('body').classList.remove('mu-overview', 'mu-idle')
    root.querySelectorAll('#mu-deck svg[data-marpit-svg]').forEach((svg) => {
      svg.classList.remove('mu-active')
      svg.removeAttribute('tabindex')
    })
    root.querySelectorAll('body[class=""], #mu-deck svg[class=""]').forEach((node) => node.removeAttribute('class'))
    delete root.dataset.muRenderMs
    delete root.dataset.muReadyMs
    const blob = new Blob([`<!DOCTYPE html>\n${root.outerHTML}`], { type: 'text/html' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `${document.documentElement.dataset.muName || 'slides'}_rendered.html`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 10000)
  }

  function onKey(e) {
    if (e.altKey || e.ctrlKey || e.metaKey) return
    if (e.target.closest && e.target.closest('button') && (e.key === ' ' || e.key === 'Enter')) return
    if (inOverview()) {
      const slide = e.target.closest && e.target.closest('svg[data-marpit-svg]')
      if (e.key === 'Enter' && slide) go(slides.indexOf(slide))
      if (e.key === 'Enter' || e.key === 'Escape' || e.key === 'o') setOverview(false)
      return
    }
    const actions = {
      ArrowRight: () => go(current + 1), ArrowDown: () => go(current + 1), PageDown: () => go(current + 1),
      ArrowLeft: () => go(current - 1), ArrowUp: () => go(current - 1), PageUp: () => go(current - 1),
      ' ': () => go(current + (e.shiftKey ? -1 : 1)),
      Home: () => go(0), End: () => go(slides.length - 1),
      o: () => setOverview(true), f: toggleFullscreen,
    }
    if (!actions[e.key]) return
    e.preventDefault()
    actions[e.key]()
  }

  function onClick(e) {
    const control = e.target.closest('.mu-toolbar [data-mu]')
    if (control) {
      const name = control.dataset.mu
      if (name === 'prev') go(current - 1)
      if (name === 'next') go(current + 1)
      if (name === 'overview') setOverview(!inOverview())
      if (name === 'fullscreen') toggleFullscreen()
      if (name === 'save') saveCopy()
      return
    }
    const slide = e.target.closest('#mu-deck svg[data-marpit-svg]')
    if (!slide) return
    if (inOverview()) {
      go(slides.indexOf(slide))
      setOverview(false)
    } else if (!e.target.closest('a') && !String(window.getSelection())) {
      go(current + 1)
    }
  }

  function watchSwipes() {
    let x0 = null
    let y0 = null
    deck.addEventListener('touchstart', (e) => {
      x0 = e.touches[0].clientX
      y0 = e.touches[0].clientY
    }, { passive: true })
    deck.addEventListener('touchend', (e) => {
      if (x0 === null || inOverview()) return
      const dx = e.changedTouches[0].clientX - x0
      const dy = e.changedTouches[0].clientY - y0
      x0 = null
      if (Math.abs(dx) > SWIPE_PX && Math.abs(dx) > 1.5 * Math.abs(dy)) {
        e.preventDefault() // no click after a swipe
        go(current + (dx < 0 ? 1 : -1))
      }
    })
  }

  function wakeToolbar() {
    document.body.classList.remove('mu-idle')
    clearTimeout(idleTimer)
    idleTimer = setTimeout(() => document.body.classList.add('mu-idle'), IDLE_MS)
  }

  function startViewer() {
    slides = Array.from(deck.querySelectorAll('svg[data-marpit-svg]'))
    slides.forEach((svg, i) => {
      svg.setAttribute('role', 'group')
      svg.setAttribute('aria-roledescription', 'slide')
      svg.setAttribute('aria-label', `Slide ${i + 1} of ${slides.length}`)
    })
    toolbar()
    if (!(document.fullscreenEnabled || document.webkitFullscreenEnabled)) button('fullscreen').hidden = true
    document.addEventListener('keydown', onKey)
    document.addEventListener('click', onClick)
    document.addEventListener('mousemove', wakeToolbar)
    document.addEventListener('fullscreenchange', () => button('fullscreen').setAttribute('aria-pressed', String(!!fullscreenElement())))
    window.addEventListener('hashchange', () => slideFromHash() !== null && go(slideFromHash()))
    watchSwipes()
    go(slideFromHash() ?? 0)
    wakeToolbar()
    document.documentElement.dataset.muReadyMs = String(Math.round(performance.now()))
  }

  async function start() {
    try {
      if (!deck.querySelector('svg[data-marpit-svg]')) await renderDeck() // removes the status too
      startViewer()
    } catch (err) {
      if (status && status.isConnected) { // still rendering: say why on the page
        status.classList.add('mu-error')
        status.querySelector('p').textContent = `The slides could not be rendered: ${err && err.message ? err.message : err}`
      }
      throw err
    }
  }

  window.MarpUMViewer = { afterRender }
  if (deck) start()
})()
