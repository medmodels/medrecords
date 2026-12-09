// Labels, anchors and breadcrumbs.

#import "style.typ": *
#import "numbers.typ": scalar, secondary

// What an entry is called where it has to be called something: its title, or its name
// for a result without a title.
#let label-of(entry) = if entry.title != none { entry.title } else { scalar(entry.name) }

// Every entry of the report by repr(path): what it is called, its kind and its layout.
#let catalogue(entries, path) = {
  let catalogued = (:)

  for entry in entries {
    let here = path + (entry.name,)

    catalogued.insert(repr(here), (
      title: label-of(entry),
      kind: entry.kind,
      layout: entry.at("layout", default: none),
    ))

    if entry.kind == "section" {
      catalogued += catalogue(entry.entries, here)
    }
  }

  catalogued
}

#let entries = catalogue(report.entries, ())

#let entry-label(path) = label("entry" + repr(path))

// The limits and the tick labels of a number axis.
#let axis-record(axis) = (
  lim: axis.lim,
  labels: axis.ticks.map(tick => tick.last()).filter(label => label != none),
)

// A metadata marker for a picture, queried by the tests of the template. It records the
// path and kind of the entry, how the picture is set and what its drawing recorded.
#let rendered(path, kind, picture, ..record) = {
  let recorded = (path: path, kind: kind, picture: picture) + record.named()

  [#metadata(recorded) <rendering>]
}

#let is-prefix(prefix, path) = prefix.len() <= path.len() and path.slice(0, prefix.len()) == prefix

// The segments of a path as (title, target) pairs. Prefixes shared with `within` are
// left out, as are sections of the `skipped` layouts that the path continues into. A name
// without an entry is shown as text and has none as its target.
#let segments(path, within, skipped: ("inline", "appendix")) = {
  let parts = ()

  for index in range(path.len()) {
    let prefix = path.slice(0, index + 1)
    let entry = entries.at(repr(prefix), default: none)
    let continues = prefix.len() < path.len()

    if is-prefix(prefix, within) { continue }
    if entry != none and entry.layout in skipped and continues { continue }

    if entry == none {
      parts.push((title: scalar(path.at(index)), target: none))
    } else {
      parts.push((title: entry.title, target: entry-label(prefix)))
    }
  }

  parts
}

// What an entry is called by its path: its title, or the last name of the path for an
// entry that is not in the report.
#let entry-title(path) = {
  let entry = entries.at(repr(path), default: none)

  if entry == none { scalar(path.last()) } else { entry.title }
}

// Whether the target is a numbered table or figure, which a reference names by its number.
#let is-numbered(found) = found.len() > 0 and found.first().func() == figure

#let page-of(target) = counter(page).at(target).first()

// A reference by its own words: the words, linked, with the page of the entry. An entry
// that is not in the document is printed as plain words.
#let worded-link(target, words, page-note) = {
  if query(target).len() == 0 { return words }

  link(target, words) + page-note(page-of(target))
}

// A path as a breadcrumb. The segments are joined by " / " and linked when their entry
// is in the document, followed by the page of the deepest linked segment. A reference with
// its own words prints the words instead, and one to a numbered table or figure without
// words prints its number.
#let entry-link(path, within, words: none) = context {
  let page-note(page) = h(space.tight) + box(secondary[p.~#page])

  if words != none { return worded-link(entry-label(path), words, page-note) }

  if is-numbered(query(entry-label(path))) { return ref(entry-label(path)) }

  let is-set(part) = part.target == none or query(part.target).len() > 0
  let parts = segments(path, within).map(part => {
    if is-set(part) { part } else { (title: part.title, target: none) }
  })

  if parts.len() == 0 { return entry-title(path) }

  let linked = parts.filter(part => part.target != none)
  let breadcrumb = parts.map(part => if part.target == none { part.title } else { link(part.target, part.title) }).join(" / ")

  if linked.len() == 0 { return breadcrumb }

  breadcrumb + page-note(page-of(linked.last().target))
}

// A reference in running text. A numbered table or figure is named by its number, as
// "Table 5"; any other entry by its title, with its page. A reference with its own words
// prints the words with the page. An entry that is not in the document is printed as
// plain words.
#let text-reference(reference) = context {
  let target = entry-label(reference.names)
  let words = reference.text
  let page-note(page) = [ (p.~#page)]

  if words == none and is-numbered(query(target)) { return ref(target) }

  worded-link(target, if words == none { entry-title(reference.names) } else { words }, page-note)
}

// A paragraph: a string, or strings and references.
#let prose(paragraph) = {
  if type(paragraph) == str { return paragraph }

  paragraph.map(piece => if type(piece) == str { piece } else { text-reference(piece) }).join()
}

// The breadcrumb in an appendix heading, with every segment of its path from the root,
// the appendix sections it is inside of among them. The segments before its own title
// link to the headings of their sections.
#let breadcrumb(path) = {
  let parts = segments(path, (), skipped: ("inline",))

  parts
    .enumerate()
    .map(((index, part)) => {
      if index < parts.len() - 1 and part.target != none { link(part.target, part.title) } else { part.title }
    })
    .join(" / ")
}
