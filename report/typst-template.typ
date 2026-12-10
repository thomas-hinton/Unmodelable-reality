// EPF report layout: a cover page, then body pages with a running header and
// a footer. Quarto inlines this file into the generated .typ document; the
// call with the document's metadata is in typst-show.typ.

#let epf-report(
  title: none,
  subtitle: none,
  short-title: none,
  course: none,
  course-code: none,
  group: none,
  members: (),
  teacher: none,
  class: none,
  date: none,
  footer-left: none,
  ai-statement: none,
  logo: none,
  lang: "en",
  region: "GB",
  font: ("Carlito",),
  fontsize: 11pt,
  sectionnumbering: none,
  part-page-break: false,
  doc,
) = {
  set document(title: title)
  set text(lang: lang, region: region, font: font, size: fontsize)
  set par(justify: true, leading: 0.6em, spacing: 0.9em)
  set page(paper: "a4", margin: (x: 2.2cm, top: 2.6cm, bottom: 2.4cm))
  set heading(numbering: sectionnumbering)
  show heading: set text(weight: "bold")
  show heading.where(level: 1): set text(size: 1.3em)
  show heading.where(level: 1): set block(above: 1.4em, below: 0.8em)
  show heading.where(level: 2): set text(size: 1.1em)
  // Each of the four parts may start on a new page, if the page budget allows.
  show heading.where(level: 1): it => {
    if part-page-break { pagebreak(weak: true) }
    it
  }
  // Figure and table titles go above, the source line goes underneath.
  show figure: set figure.caption(position: top)
  show figure: set block(above: 1.2em, below: 1.2em)
  show figure: set text(size: 0.85em)
  show figure.caption: set text(size: fontsize, weight: "bold")
  // APA 7 reference list: hanging indent, ragged right.
  show <refs>: set par(hanging-indent: 1.27cm, justify: false)

  let rule = line(length: 100%, stroke: 0.6pt)
  let small = 0.82em

  // Cover page: no header, no footer, not counted in "Page X of Y".
  page(header: none, footer: none)[
    #if logo != none { align(center, image(logo, width: 4.2cm)) }
    #v(1.2cm)
    #align(center)[
      #text(size: 1.15em)[#course] \
      #text(size: 1em)[#course-code]
    ]
    #v(0.6cm)
    #rule
    #v(0.3cm)
    #align(center)[
      #text(size: 1.9em, weight: "bold")[#title]
      #if subtitle != none {
        v(0.2cm)
        text(size: 1.35em)[#subtitle]
      }
    ]
    #v(0.3cm)
    #rule
    #v(1.4cm)
    #text(size: 1.2em, weight: "bold")[General information]
    #v(0.2cm)
    #grid(
      columns: (auto, 1fr),
      column-gutter: 1.2em,
      row-gutter: 0.7em,
      [*Group members*], members.join(linebreak()),
      [*Teacher*], teacher,
      [*Class*], class,
      [*Date*], date,
    )
    #v(1fr)
    #if ai-statement != none {
      set text(size: 0.9em)
      set par(justify: true)
      [*Statement on the use of AI.* #ai-statement]
    }
  ]

  // Body pages are numbered from 1.
  counter(page).update(1)
  set page(
    header: {
      set text(size: small)
      grid(columns: (1fr, auto), short-title, group)
      v(-0.5em)
      line(length: 100%, stroke: 0.4pt)
    },
    footer: context {
      set text(size: small)
      line(length: 100%, stroke: 0.4pt)
      v(-0.4em)
      grid(
        columns: (1fr, auto, 1fr),
        align: (left, center, right),
        footer-left,
        [Page #counter(page).display() of #counter(page).final().first()],
        members.join(", "),
      )
    },
  )

  doc
}
