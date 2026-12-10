// Passes the report's metadata (the YAML header of report.qmd) to the EPF
// layout defined in typst-template.typ.

#show: doc => epf-report(
  title: [$title$],
$if(subtitle)$
  subtitle: [$subtitle$],
$endif$
  short-title: [$short-title$],
  course: [$course$],
  course-code: [$course-code$],
$if(group)$
  group: [$group$],
$endif$
  members: ($for(members)$[$members$],$endfor$),
  teacher: [$teacher$],
  class: [$class$],
  date: [$date$],
  school-year: [$school-year$],
  ai-statement: [$ai-statement$],
  cover-logo: "$cover-logo$",
$if(lang)$
  lang: "$lang$",
$endif$
$if(region)$
  region: "$region$",
$endif$
$if(section-numbering)$
  section-numbering: "$section-numbering$",
$endif$
  part-page-break: $if(part-page-break)$true$else$false$endif$,
  doc,
)
