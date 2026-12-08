#!/usr/bin/env node
/*
 * Highlight code blocks with the vendored highlight.js (marp-um notes).
 *
 * Usage:
 *   node highlight_node.js HIGHLIGHT.min.js < blocks.json > highlighted.json
 *
 * stdin: a JSON array of [language, code] pairs. stdout: a JSON array with,
 * for each pair, the highlighted HTML, or null when highlight.js does not know
 * the language (the block then stays plain, as marp-core leaves it). The
 * options are marp-core's (ignoreIllegals), so notes and slides color alike.
 *
 * make_notes.py passes the path of _vendor/highlight.min.js (or a .js.txt copy,
 * should a host rename it); the file is run as a script, which defines the
 * global hljs.
 */
'use strict'

const fs = require('fs')
const vm = require('vm')

function main(argv) {
  if (argv.length !== 1) {
    process.stderr.write('Usage: node highlight_node.js HIGHLIGHT.min.js < blocks.json\n')
    return 2
  }
  vm.runInThisContext(fs.readFileSync(argv[0], 'utf8'), { filename: argv[0] })
  const hljs = globalThis.hljs
  const blocks = JSON.parse(fs.readFileSync(0, 'utf8'))
  const out = blocks.map(([lang, code]) =>
    lang && hljs.getLanguage(lang) ? hljs.highlight(code, { language: lang, ignoreIllegals: true }).value : null,
  )
  process.stdout.write(JSON.stringify(out))
  return 0
}

process.exitCode = main(process.argv.slice(2))
