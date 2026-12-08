// Source of the marp-um engine bundle (skills/marp-um/scripts/_vendor/marp-core.bundle.js).
//
// tools/build_marp_bundles.py bundles this file with esbuild into one IIFE that
// defines the global MarpUM. The same file runs under plain `node` (tier 2,
// scripts/render_node.js) and in a browser from file:// (tier 3, the
// self-rendering page), with no network and no node_modules.
//
//   MarpUM.render(markdown, themeCss, options) -> {html, css, comments, meta, math}
//   MarpUM.browser(target)    marp-core's browser helpers: auto-scaling of code
//                             and headings, plus the Safari SVG polyfill
//   MarpUM.versions           {marpCore}
//
// render() applies the options every tier shares (MathJax, no Twemoji images,
// inline SVG) and the parts of marp-cli 4.5.1 that change the HTML: the
// metadata directives (title, author, ...), the title taken from the first
// top-level heading, and the --theme override of the deck's theme directive.

import { Marp } from '@marp-team/marp-core'

// The options every tier uses. marp-cli gets the same ones from engine.py's
// config file; the HTML allowlist stays marp-core's default.
const SHARED_OPTIONS = {
  math: 'mathjax',
  emoji: { shortcode: true, unicode: false }, // :smile: -> unicode; no CDN images
  inlineSVG: true,
}

// The marp-cli bespoke template's container: slides go in <div id=":$p">.
const BESPOKE_CONTAINER = { tag: 'div', id: ':$p' }

// Global directives marp-cli adds for page metadata (its meta plugin).
function metaDirectives(md) {
  const { marpit } = md
  const text = (key) => (v) => (typeof v === 'string' ? { [key]: v } : {})
  Object.assign(marpit.customDirectives.global, {
    author: text('marpCLIAuthor'),
    description: text('marpCLIDescription'),
    image: text('marpCLIImage'),
    title: text('marpCLITitle'),
    url: (v) => {
      if (typeof v !== 'string') return {}
      try {
        new URL(v) // marp-cli ignores a canonical URL it cannot parse
      } catch {
        return {}
      }
      return { marpCLIURL: v }
    },
    keywords: (v) => {
      const list = Array.isArray(v) ? v : typeof v === 'string' ? v.split(',').map((s) => s.trim()) : []
      const unique = [...new Set(list.filter((s) => typeof s === 'string' && s))]
      return unique.length > 0 ? { marpCLIKeywords: unique } : {}
    },
  })

  // With no title directive, marp-cli uses the highest-level heading.
  md.core.ruler.after('marpit_directives_global_parse', 'marp_um_title_detection', (state) => {
    if (state.inlineMode) return false
    const global = state.md.marpit.lastGlobalDirectives
    if (!global || 'marpCLITitle' in global) return false
    let best = { level: Number.MAX_SAFE_INTEGER }
    state.tokens.forEach((token, i) => {
      const m = token.type === 'heading_open' && !token.hidden && token.tag.match(/^h([1-6])$/i)
      const next = state.tokens[i + 1]
      if (m && next && next.type === 'inline' && Number(m[1]) < best.level) {
        best = { level: Number(m[1]), content: next.content.trim() }
      }
    })
    if (best.content) global.marpCLITitle = best.content
    return false
  })
}

// marp-cli's --theme: a global theme directive appended after the deck's own.
function overrideTheme(name) {
  return (md) => {
    md.core.ruler.after('inline', 'marp_um_override_theme', (state) => {
      if (state.inlineMode) return
      const token = new state.Token('marpit_comment', '', 0)
      token.hidden = true
      token.content = `theme: ${name}`
      token.markup = `<!-- theme: ${name} -->`
      token.meta = { marpitParsedDirectives: { theme: name }, marpitCommentParsed: 'marp-um-theme' }
      state.tokens.push(token)
    })
  }
}

// The TeX source of every formula, in the order the formulas appear in the HTML.
function recordMath(md, math) {
  for (const rule of ['marp_math_inline', 'marp_math_block']) {
    const original = md.renderer.rules[rule]
    md.renderer.rules[rule] = (tokens, idx, ...rest) => {
      math.push(tokens[idx].content)
      return original(tokens, idx, ...rest)
    }
  }
}

function themeName(themeCss) {
  const m = themeCss.match(/@theme\s+([^\s*]+)/)
  if (!m) throw new Error('The theme CSS has no "/* @theme name */" comment.')
  return m[1]
}

export function render(markdown, themeCss, options = {}) {
  const { lang = 'en', ...rest } = options
  const marp = new Marp({
    ...SHARED_OPTIONS,
    container: BESPOKE_CONTAINER,
    slideContainer: [],
    lang,
    ...rest,
  })
  marp.themeSet.add(themeCss)
  const theme = themeName(themeCss)
  const math = []
  marp.use(metaDirectives).use(overrideTheme(theme))
  recordMath(marp.markdown, math)

  const source = markdown.charCodeAt(0) === 0xfeff ? markdown.slice(1) : markdown
  const { html, css, comments } = marp.render(source)
  const global = marp.lastGlobalDirectives || {}
  const meta = {
    theme,
    title: global.marpCLITitle,
    author: global.marpCLIAuthor,
    description: global.marpCLIDescription,
    image: global.marpCLIImage,
    keywords: global.marpCLIKeywords,
    url: global.marpCLIURL,
    lang: global.lang || lang,
    width: marp.themeSet.getThemeProp(theme, 'widthPixel'),
    height: marp.themeSet.getThemeProp(theme, 'heightPixel'),
    slides: (html.match(/<svg data-marpit-svg=""/g) || []).length,
  }
  return { html, css, comments, meta, math }
}

// marp-core's browser module defines custom elements at load time, which
// would fail under node, so it is loaded on first use (in a browser only).
export function browser(target) {
  return require('@marp-team/marp-core/browser').browser(target)
}

export const versions = { marpCore: MARP_CORE_VERSION } // eslint-disable-line no-undef
