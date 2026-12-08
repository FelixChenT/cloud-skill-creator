#!/usr/bin/env node
/*
 * Render a Marp deck to slides HTML with plain node (marp-um tier 2).
 *
 * Usage:
 *   node render_node.js DECK.md THEME.css OUT.html
 *
 * Uses only node's standard library and the vendored files in _vendor/:
 *   marp-core.bundle.js   the engine (marp-core 4.4.0), shared with tier 3
 *   bespoke.js            marp-cli 4.5.1's viewer script (keys, swipe,
 *                         fullscreen, overview, presenter view)
 *   bespoke.css           marp-cli 4.5.1's bespoke template stylesheet
 * Each may also be named <name>.txt, in case a host renames .js files.
 *
 * The page is marp-cli 4.5.1's bespoke template, written out here, with the
 * same head, controls and slide container, so the HTML matches
 * `marp --html` output for the same options (engine.py passes those options
 * to both). Two parts of the template are left out because marp-um decks
 * never use them: presenter notes (engine.py strips every comment first) and
 * the transition styles (engine.py turns transitions off in tier 1 too).
 *
 * engine.py calls this with a comment-stripped copy of the deck; call it
 * directly only on a deck without comments. Prints one line of JSON:
 * {"slides": N, "title": "...", "theme": "...", "marpCore": "4.4.0"}.
 */
'use strict'

const fs = require('fs')
const path = require('path')
const vm = require('vm')

const VENDOR = path.join(__dirname, '_vendor')

function vendorFile(name) {
  for (const candidate of [name, `${name}.txt`]) {
    const file = path.join(VENDOR, candidate)
    if (fs.existsSync(file)) return file
  }
  throw new Error(`Missing ${path.join(VENDOR, name)} (or ${name}.txt).`)
}

// The bundle is an IIFE that defines the global MarpUM; running it as a
// script (not require) works whatever the file is named.
function loadEngine() {
  const file = vendorFile('marp-core.bundle.js')
  vm.runInThisContext(fs.readFileSync(file, 'utf8'), { filename: file })
  return globalThis.MarpUM
}

// Escaping as in pug's runtime, which marp-cli's templates use.
const escape = (text) => String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c])
const attr = (key, value) => (value == null || value === false ? '' : ` ${key}="${escape(value)}"`)

// marp-cli's on-screen controls, verbatim.
const OSC =
  '<div class="bespoke-marp-osc">' +
  '<button data-bespoke-marp-osc="prev" tabindex="-1" title="Previous slide">Previous slide</button>' +
  '<span data-bespoke-marp-osc="page"></span>' +
  '<button data-bespoke-marp-osc="next" tabindex="-1" title="Next slide">Next slide</button>' +
  '<button data-bespoke-marp-osc="fullscreen" tabindex="-1" title="Toggle fullscreen (f)">Toggle fullscreen</button>' +
  '<button data-bespoke-marp-osc="overview" tabindex="-1" title="Toggle overview view (o)">Toggle overview view</button>' +
  '<button data-bespoke-marp-osc="presenter" tabindex="-1" title="Open presenter view (p)">Open presenter view</button>' +
  '</div>'

// marp-cli 4.5.1's bespoke template (its pug source, in the same order).
function bespokePage({ html, css, meta }, bespokeCss, bespokeJs) {
  const { title, author, description, keywords, url, image, lang } = meta
  let page = `<!DOCTYPE html><html${attr('lang', lang)}><head>`
  if (title) {
    page += `<title>${escape(title)}</title><meta property="og:title"${attr('content', title)}>`
    if (image) page += `<meta property="og:image:alt"${attr('content', title)}>`
  }
  if (author) page += `<meta name="author"${attr('content', author)}><meta property="article:author"${attr('content', author)}>`
  if (description) page += `<meta name="description"${attr('content', description)}><meta property="og:description"${attr('content', description)}>`
  if (keywords && keywords.length > 1) page += `<meta name="keywords"${attr('content', keywords.join(','))}>`
  if (url) page += `<link rel="canonical"${attr('href', url)}><meta property="og:url"${attr('content', url)}>`
  if (image) page += `<meta property="og:image"${attr('content', image)}>`
  page +=
    '<meta charset="UTF-8"><meta name="viewport" content="width=device-width,height=device-height,initial-scale=1.0">' +
    '<meta name="apple-mobile-web-app-capable" content="yes"><meta http-equiv="X-UA-Compatible" content="ie=edge">' +
    `<meta property="og:type" content="website"><meta name="twitter:card"${attr('content', title && image ? 'summary_large_image' : 'summary')}>`
  page += `<style>${bespokeCss}</style><style>${css}</style></head><body>`
  page += OSC + html
  page += `<script>${bespokeJs}</script></body></html>`
  return page
}

function main(argv) {
  if (argv.length !== 3) {
    process.stderr.write('Usage: node render_node.js DECK.md THEME.css OUT.html\n')
    return 2
  }
  const [deck, theme, out] = argv
  const MarpUM = loadEngine()
  const result = MarpUM.render(fs.readFileSync(deck, 'utf8'), fs.readFileSync(theme, 'utf8'))
  const bespokeCss = fs.readFileSync(vendorFile('bespoke.css'), 'utf8')
  const bespokeJs = fs.readFileSync(vendorFile('bespoke.js'), 'utf8')
  fs.writeFileSync(out, bespokePage(result, bespokeCss, bespokeJs))
  const { slides, title, theme: name } = result.meta
  process.stdout.write(JSON.stringify({ slides, title, theme: name, marpCore: MarpUM.versions.marpCore }) + '\n')
  return 0
}

process.exitCode = main(process.argv.slice(2))
