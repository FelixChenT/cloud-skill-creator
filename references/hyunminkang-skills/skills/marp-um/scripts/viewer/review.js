/*
 * marp-um review page: the page make_review.py writes.
 *
 * The page holds the deck Markdown and the theme (base64), the engine bundle
 * (window.MarpUM) and a JSON block (#mu-review-data) with the deck name,
 * build stamp, slide titles and the slides to show. On open this script
 *   1. renders the deck with the options every tier uses (MarpUM.render),
 *      applies the tier-3 viewer's accessibility fixes (viewer.js, loaded
 *      before this script: formula labels, table captions and scopes, links
 *      in a new tab) and starts marp-core's browser helpers (auto-scaling,
 *      Safari polyfill),
 *   2. keeps the slides make_review.py chose, each with a heading (number and
 *      title) and a labelled comment box; the slides stay direct children of
 *      Marp's container, so the theme's selectors still match them,
 *   3. measures each slide once fonts and images are in, with measure.js
 *      (window.MarpUMMeasure, loaded before this script, the code
 *      measure_slides.py also runs on a tiers 1-2 slides page):
 *      overflowing slides get a red outline and a note, and are listed at
 *      the top, as are slides with math errors and list items and slide
 *      titles (h1, h2) whose own text wraps onto a second line; the
 *      results also go into a JSON block (#mu-measured) that build_deck.py
 *      reads from a headless browser,
 *   4. keeps comments in localStorage under "marp-um-review:<deck>:<stamp>"
 *      (every access in try/catch; without storage the page still works), and
 *   5. "Copy feedback" copies a header line naming the deck, then one line per
 *      commented slide, "Slide 12 (Title): comment"; when the clipboard is
 *      blocked it shows the text in a box to copy by hand, and "Download
 *      feedback" saves it as <deck>_feedback.txt.
 */
(function () {
  'use strict'

  const data = JSON.parse(document.getElementById('mu-review-data').textContent)
  const host = document.getElementById('mu-slides')
  const statusLine = document.getElementById('mu-review-status')
  const KEY = `marp-um-review:${data.deck}:${data.stamp}`
  const M = window.MarpUMMeasure // measure.js
  const SAVE_MS = 400
  const titles = {}
  data.slides.forEach((s) => (titles[s.n] = s.title))

  let saveTimer = 0

  // ---- storage -------------------------------------------------------------

  function loadComments() {
    try {
      return JSON.parse(window.localStorage.getItem(KEY) || '{}') || {}
    } catch (e) {
      return {}
    }
  }

  function storeComments() {
    const state = {}
    document.querySelectorAll('textarea[data-mu-slide]').forEach((box) => {
      if (box.value.trim()) state[box.dataset.muSlide] = box.value
    })
    try {
      window.localStorage.setItem(KEY, JSON.stringify(state))
      return true
    } catch (e) {
      return false
    }
  }

  function storageWorks() {
    try {
      const probe = `${KEY}:probe`
      window.localStorage.setItem(probe, '1')
      window.localStorage.removeItem(probe)
      return true
    } catch (e) {
      return false
    }
  }

  // ---- feedback text -------------------------------------------------------

  const oneLine = (text) => text.split(/\r?\n/).map((s) => s.trim()).filter(Boolean).join(' / ')

  function feedbackText() {
    const lines = []
    const general = document.getElementById('mu-comment-general').value.trim()
    if (general) lines.push(`Whole deck: ${oneLine(general)}`)
    document.querySelectorAll('textarea[data-mu-slide]').forEach((box) => {
      const n = box.dataset.muSlide
      if (n === 'general' || !box.value.trim()) return
      lines.push(`Slide ${n} (${titles[n] || 'no title'}): ${oneLine(box.value)}`)
    })
    if (!lines.length) return ''
    return [`Feedback on ${data.deck}.md (${data.title}), ${data.stamp}`, ...lines].join('\n') + '\n'
  }

  function say(text) {
    statusLine.textContent = ''
    setTimeout(() => (statusLine.textContent = text), 50) // re-announced even if unchanged
  }

  function showFallback(text) {
    const box = document.getElementById('mu-fallback-text')
    document.getElementById('mu-fallback').hidden = false
    box.value = text
    box.focus()
    box.select()
    try {
      return document.execCommand('copy')
    } catch (e) {
      return false
    }
  }

  async function copyFeedback() {
    const text = feedbackText()
    if (!text) {
      say('Nothing to copy yet: no comment has been typed.')
      return
    }
    const count = text.trim().split('\n').length - 1
    try {
      await navigator.clipboard.writeText(text)
      say(`Copied ${count} comment line${count === 1 ? '' : 's'}. Paste them into the chat.`)
    } catch (e) {
      if (showFallback(text)) say(`Copied ${count} comment line${count === 1 ? '' : 's'}. Paste them into the chat.`)
      else say('This page may not use the clipboard here. Use Download feedback, or copy the text in the box.')
    }
  }

  function downloadFeedback() {
    const text = feedbackText()
    if (!text) {
      say('Nothing to download yet: no comment has been typed.')
      return
    }
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
    link.download = `${data.deck}_feedback.txt`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 10000)
    showFallback(text) // also on the page, in case the download is blocked too
    say(`Saved ${data.deck}_feedback.txt (if your browser allows downloads here); the text is also in the box.`)
  }

  // ---- rendering -----------------------------------------------------------

  function decode(id) {
    const text = atob(document.getElementById(id).textContent.trim())
    return new TextDecoder().decode(Uint8Array.from(text, (c) => c.charCodeAt(0)))
  }

  function element(tag, props, text) {
    const node = document.createElement(tag)
    Object.assign(node, props || {})
    if (text) node.textContent = text
    return node
  }

  function commentBox(n, saved) {
    const panel = element('div', { className: 'mu-note' })
    panel.appendChild(element('ul', { className: 'mu-flags' }))
    const id = `mu-comment-${n}`
    const label = element('label', { htmlFor: id }, `Comment on slide ${n}`)
    const box = element('textarea', { id, rows: 6 })
    box.dataset.muSlide = String(n)
    box.value = saved[n] || ''
    panel.append(label, box)
    return panel
  }

  function flag(n, kind, text) {
    const list = document.querySelector(`#slide-${n} ~ .mu-note .mu-flags`)
    if (list) list.appendChild(element('li', { className: `mu-flag mu-flag-${kind}` }, text))
  }

  function layout(svgs, saved) {
    const shown = new Set(data.shown)
    svgs.forEach((svg, i) => {
      const n = i + 1
      if (!shown.has(n)) {
        svg.remove()
        return
      }
      const title = titles[n]
      const head = element('h2', { className: 'mu-slide-head', id: `slide-${n}`, tabIndex: -1 },
        title ? `Slide ${n}: ${title}` : `Slide ${n}`)
      svg.setAttribute('role', 'group')
      svg.setAttribute('aria-roledescription', 'slide')
      svg.setAttribute('aria-label', `Slide ${n}`)
      svg.dataset.muSlide = String(n)
      svg.before(head)
      svg.after(commentBox(n, saved))
    })
    data.slides.forEach((s) => {
      s.retyped.forEach((t) => flag(s.n, 'retyped', `Retyped equation: ${t}`))
      s.unverified.forEach((t) => flag(s.n, 'unverified', `Unverified output: ${t}`))
    })
  }

  // ---- checks ------------------------------------------------------------

  function slideLink(n) {
    const item = element('li')
    item.appendChild(element('a', { href: `#slide-${n}` }, `Slide ${n}`))
    if (titles[n]) item.append(` (${titles[n]})`)
    return item
  }

  function report(id, intro, entries) {
    const target = document.getElementById(id)
    target.textContent = ''
    target.appendChild(element('p', null, intro))
    if (!entries.length) return
    const list = element('ul')
    entries.forEach(([n, text]) => {
      const item = slideLink(n)
      item.append(`: ${text}`)
      list.appendChild(item)
    })
    target.appendChild(list)
  }

  async function checkSlides(svgs) {
    await M.settle(host)
    const result = M.measureAll(svgs)
    const { overflow, wraps, titles: titleWraps, math } = result
    overflow.forEach(([n, text]) => {
      const svg = host.querySelector(`svg[data-mu-slide="${n}"]`)
      if (svg) svg.classList.add('mu-overflow')
      flag(n, 'overflow', `Overflow: ${text}`)
    })
    wraps.forEach(([n, item]) => flag(n, 'wrap', `Bullet wraps: ${item}`))
    titleWraps.forEach(([n, title]) => flag(n, 'wrap', `Title wraps: ${title}`))
    math.forEach(([n, text]) => flag(n, 'math', `Math error: ${text}`))
    report('mu-check-overflow', overflow.length
      ? `Overflow: ${overflow.length === 1 ? '1 slide runs' : `${overflow.length} slides run`} past the content area:`
      : 'Overflow: none; every slide shown fits.', overflow)
    report('mu-check-math', math.length ? 'Math errors:' : 'Math errors: none.', math)
    report('mu-check-wrap', wraps.length
      ? 'Bullets that wrap onto a second line (shorten or split them):'
      : 'Bullets that wrap: none.', wraps)
    report('mu-check-title', titleWraps.length
      ? 'Titles that wrap onto a second line (shorten them, or narrow the figure):'
      : 'Titles that wrap: none.', titleWraps)
    M.publish(result) // for build_deck.py, which reads the page from a headless browser
  }

  // ---- start ---------------------------------------------------------------

  async function start() {
    const rendering = document.getElementById('mu-rendering')
    const saved = loadComments()
    document.getElementById('mu-storage').textContent = storageWorks()
      ? 'Comments are kept in this browser, for this build of the deck, until you clear its site data.'
      : 'This browser does not let the page keep comments: copy or download your feedback before closing it.'
    const general = document.getElementById('mu-comment-general')
    general.dataset.muSlide = 'general'
    general.value = saved.general || ''

    await M.nextFrame() // let "Rendering..." paint first
    const result = window.MarpUM.render(decode('mu-markdown'), decode('mu-theme'))
    document.head.appendChild(element('style', { textContent: result.css }))
    host.innerHTML = result.html
    window.MarpUMViewer.afterRender(host, result.math)
    window.MarpUM.browser(document)
    document.querySelectorAll('[data-mu-engine]').forEach((node) => node.remove())
    rendering.remove()

    const svgs = Array.from(host.querySelectorAll('svg[data-marpit-svg]'))
    const notes = data.warnings.slice()
    if (svgs.length !== data.total) {
      notes.push(`The page drew ${svgs.length} slides where the build counted ${data.total}; ` +
        'slide numbers and titles may be off.')
    }
    if (notes.length) report('mu-check-count', notes.join(' '), [])
    layout(svgs, saved)

    document.addEventListener('input', (e) => {
      if (!e.target.matches || !e.target.matches('textarea[data-mu-slide]')) return
      clearTimeout(saveTimer)
      saveTimer = setTimeout(storeComments, SAVE_MS)
    })
    window.addEventListener('pagehide', storeComments)
    document.getElementById('mu-copy').addEventListener('click', copyFeedback)
    document.getElementById('mu-download').addEventListener('click', downloadFeedback)
    if (/^#slide-\d+$/.test(location.hash)) {
      const target = document.querySelector(location.hash)
      if (target) target.scrollIntoView()
    }

    await checkSlides(Array.from(host.querySelectorAll('svg[data-mu-slide]')))
    document.documentElement.dataset.muReviewReady = '1'
  }

  start().catch((err) => {
    const rendering = document.getElementById('mu-rendering')
    const text = `The slides could not be rendered: ${err && err.message ? err.message : err}`
    if (rendering) {
      rendering.classList.add('mu-error')
      rendering.querySelector('p').textContent = text
    }
    document.documentElement.dataset.muReviewReady = 'error'
    throw err
  })
})()
