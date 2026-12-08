/*
 * marp-um slide measuring, shared by the review page (review.js) and the
 * light copy of a tiers 1-2 slides page that measure_slides.py opens.
 *
 * window.MarpUMMeasure:
 *   settle(root)      waits for fonts, the images under root (at most
 *                     IMAGE_MS) and two frames (auto-scaling settles after
 *                     layout)
 *   measureAll(svgs)  measures each slide (svg[data-marpit-svg] with
 *                     data-mu-slide = its number) and returns {overflow,
 *                     wraps, titles, math, sizes, slides}: overflow, wraps,
 *                     titles and math as [slide, text] pairs
 *   publish(result)   puts the result in a JSON block (#mu-measured), which
 *                     measure_slides.py reads from a headless browser
 *   standalone()      for the light copy: numbers every slide, settles,
 *                     measures, publishes, and marks the page ready
 *                     (data-mu-review-ready="1", or "error")
 *
 * The checks, in slide pixels:
 *   overflow   the content's bottom and right edges against the slide's
 *              padding (where the footer and page number sit);
 *   wraps      list items whose own text runs over two or more lines and is
 *              taller than WRAP_LINES line heights;
 *   titles     slide titles (h1, h2) that wrap the same way, common beside
 *              a `bg right` figure, which narrows the text column;
 *   math       MathJax errors and unknown commands (red text).
 */
(function () {
  'use strict'

  const TOLERANCE = 2 // px of slide space ignored when measuring (rounding)
  const WRAP_LINES = 1.6 // a list item taller than this many line heights wraps
  const IMAGE_MS = 5000
  const FRAME_MS = 250

  // After the next frame is drawn; or after FRAME_MS where no frames come
  // (a hidden tab, a headless browser).
  const nextFrame = () => new Promise((resolve) => {
    let done = false
    const go = () => {
      if (!done) setTimeout(resolve)
      done = true
    }
    requestAnimationFrame(go)
    setTimeout(go, FRAME_MS)
  })

  function contentSection(svg) {
    const section = svg.querySelector('foreignObject > section:not([data-marpit-advanced-background="background"])' +
      ':not([data-marpit-advanced-background="pseudo"])')
    return section && section.offsetHeight ? section : null
  }

  // The slide's content against its padding, in slide pixels: {text, content,
  // used, room}; text says how far the content runs past the padding (null
  // when it fits), content is the content's height, used how far its bottom
  // lies below the top padding, and room the height between the paddings.
  // null for a slide with no content.
  function measure(svg) {
    const section = contentSection(svg)
    if (!section) return null
    const box = section.getBoundingClientRect()
    const scale = box.height / section.offsetHeight
    const style = getComputedStyle(section)
    let top = Infinity
    let bottom = -Infinity
    let right = -Infinity
    Array.from(section.children).forEach((child) => {
      if (/^(header|footer|style|script)$/i.test(child.tagName)) return
      const r = child.getBoundingClientRect()
      if (!r.width && !r.height) return
      top = Math.min(top, (r.top - box.top) / scale)
      bottom = Math.max(bottom, (r.bottom - box.top) / scale)
      right = Math.max(right, (r.right - box.left) / scale)
    })
    if (bottom === -Infinity) return null
    const width = section.offsetWidth
    const height = section.offsetHeight
    const parts = []
    const tall = Math.max(bottom - (height - parseFloat(style.paddingBottom)),
      parseFloat(style.paddingTop) - top)
    const wide = right - (width - parseFloat(style.paddingRight))
    if (tall > TOLERANCE) parts.push(`${Math.round(tall)} px too tall`)
    if (wide > TOLERANCE) parts.push(`${Math.round(wide)} px too wide`)
    const result = {
      text: null,
      content: Math.round(bottom - top),
      used: Math.round(bottom - parseFloat(style.paddingTop)),
      room: Math.round(height - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom))
    }
    if (!parts.length) return result
    const clipped = bottom > height + TOLERANCE || right > width + TOLERANCE || top < -TOLERANCE
    result.text = parts.join(', ') + (clipped ? '; cut off at the slide edge' : '; runs into the footer area')
    return result
  }

  // The lines an element's own text takes (not its nested lists, code,
  // tables or display math): {lines, tall (in slide pixels), lineHeight,
  // text}. A tall inline formula alone does not count as a second line: the
  // lines are told apart by position. null for an element with no text.
  function textLines(el, scale) {
    const rects = []
    const words = []
    const walk = (node) => {
      node.childNodes.forEach((child) => {
        if (child.nodeType === Node.TEXT_NODE) {
          if (!child.textContent.trim()) return
          const range = document.createRange()
          range.selectNodeContents(child)
          rects.push(...Array.from(range.getClientRects()))
          words.push(child.textContent)
        } else if (child.nodeType === Node.ELEMENT_NODE) {
          const tag = child.tagName.toLowerCase()
          if (/^(ul|ol|pre|table|blockquote|img|svg)$/.test(tag)) return
          if (tag === 'mjx-container') {
            if (child.getAttribute('display') !== 'true') {
              rects.push(child.getBoundingClientRect())
              words.push('[math]')
            }
            return
          }
          walk(child)
        }
      })
    }
    walk(el)
    const boxes = rects.filter((r) => r.width > 0 && r.height > 0).sort((a, b) => a.top - b.top)
    if (!boxes.length) return null
    let lines = 0
    let lineBottom = -Infinity
    boxes.forEach((r) => {
      if ((r.top + r.bottom) / 2 > lineBottom) {
        lines += 1
        lineBottom = r.bottom
      } else {
        lineBottom = Math.max(lineBottom, r.bottom)
      }
    })
    const tall = (Math.max(...boxes.map((r) => r.bottom)) - boxes[0].top) / scale
    const style = getComputedStyle(el)
    const lineHeight = parseFloat(style.lineHeight) || 1.2 * parseFloat(style.fontSize)
    const text = words.join('').replace(/\s+/g, ' ').trim()
    return { lines, tall, lineHeight, text: text.length > 60 ? text.slice(0, 57) + '...' : text }
  }

  // Elements of a slide (selector) whose own text runs over two or more
  // lines and is taller than WRAP_LINES line heights, as '"text" (N lines)'.
  function wrapped(svg, selector) {
    const section = contentSection(svg)
    if (!section) return []
    const scale = section.getBoundingClientRect().height / section.offsetHeight
    const found = []
    section.querySelectorAll(selector).forEach((el) => {
      if (el.closest('header, footer')) return
      const info = textLines(el, scale)
      if (!info || info.lines < 2 || info.tall <= WRAP_LINES * info.lineHeight) return
      found.push(`"${info.text}" (${info.lines} lines)`)
    })
    return found
  }

  // List items whose own text wraps: a one-line bullet that runs onto a
  // second line.
  function wrappedItems(svg) {
    return wrapped(svg, 'li')
  }

  // Slide titles (h1, h2) that take two or more lines, common beside a
  // `bg right` figure, which narrows the text column.
  function wrappedTitles(svg) {
    return wrapped(svg, 'h1, h2')
  }

  // TeX errors become merror nodes; unknown commands, red mtext. The error's
  // text, or null.
  function mathError(svg) {
    const error = svg.querySelector('[data-mjx-error], [data-mml-node="merror"]')
    const unknown = svg.querySelector('[data-mml-node="mtext"][fill="red"]')
    if (!error && !unknown) return null
    return error ? error.getAttribute('data-mjx-error') || 'a formula did not render'
      : 'red text in a formula, often a command MathJax does not know'
  }

  async function settle(root) {
    if (document.fonts && document.fonts.ready) await document.fonts.ready
    // img.decode() never settles for images inside foreignObject in some
    // browsers; wait for load events instead, and never longer than IMAGE_MS.
    const loaded = (img) => (img.complete ? null : new Promise((resolve) => {
      img.addEventListener('load', resolve, { once: true })
      img.addEventListener('error', resolve, { once: true })
    }))
    const images = Promise.all(Array.from(root.querySelectorAll('img')).map(loaded))
    await Promise.race([images, new Promise((resolve) => setTimeout(resolve, IMAGE_MS))])
    await nextFrame()
    await nextFrame() // auto-scaling settles after layout
  }

  function measureAll(svgs) {
    const overflow = []
    const math = []
    const wraps = []
    const titles = []
    const sizes = []
    svgs.forEach((svg) => {
      const n = Number(svg.dataset.muSlide)
      const size = measure(svg)
      if (size) sizes.push({ slide: n, content: size.content, used: size.used, room: size.room })
      if (size && size.text) overflow.push([n, size.text])
      wrappedItems(svg).forEach((item) => wraps.push([n, item]))
      wrappedTitles(svg).forEach((title) => titles.push([n, title]))
      const error = mathError(svg)
      if (error) math.push([n, error])
    })
    return { overflow, wraps, titles, math, sizes, slides: svgs.length }
  }

  function publish(result) {
    const out = document.createElement('script')
    out.type = 'application/json'
    out.id = 'mu-measured'
    out.textContent = JSON.stringify(result).replace(/</g, '\\u003c')
    document.body.appendChild(out)
  }

  async function standalone() {
    try {
      const svgs = Array.from(document.querySelectorAll('svg[data-marpit-svg]'))
      svgs.forEach((svg, i) => (svg.dataset.muSlide = String(i + 1)))
      await settle(document)
      publish(measureAll(svgs))
      document.documentElement.dataset.muReviewReady = '1'
    } catch (err) {
      document.documentElement.dataset.muReviewReady = 'error'
      throw err
    }
  }

  window.MarpUMMeasure = { settle, measureAll, publish, standalone, nextFrame, WRAP_LINES }
})()
