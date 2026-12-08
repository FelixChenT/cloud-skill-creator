// Stands in for KaTeX in the marp-um engine bundle. marp-um renders math with
// MathJax only, so KaTeX (and its CDN font URLs) never enters the bundle. A
// deck that switches to KaTeX gets this error in place of each formula.
function renderToString() {
  throw new Error('KaTeX is not bundled with marp-um; use "math: mathjax".')
}

module.exports = { renderToString, version: '0.0.0-stub' }
