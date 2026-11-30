# Output concept: what a finished document looks like

Calibrated on the Constitution page of the vault (`acts/volume-15/bdlaws-act-367.md`), the most checked page. Every document kind follows the same ideas; what differs is the unit (section, paragraph, notification).

## Shared by all kinds
1. Front matter: `title` (a real title, never a file name or a page header), `description`, `tags`, `source_file`/`source_url`, `year`, `language`, and for the library `category`, `subtype`, `kind`, `source`.
2. One H1 with the title, nothing repeated under it.
3. No conversion garbage: control characters, page numbers, running headers, dot leaders, legacy-font text (converted, or marked `[…]` when it cannot be read).
4. Original numbering shown as printed: `1. <!--n:(১)--> text`, nested three spaces per level, never a counter that restarts.
5. Every legal reference is a link: act names and citations, "section N of the X Act" (also lists of sections), "Article N of the Constitution", "clause (b)" inside the same section, "para 14" inside a judgment.
6. A list after a lead-in that ends in ":" is set in from the margin, a short lead-in ("Provided that:") is a bold line.
7. Tables only when they are tables; a table that is one spaced-out line is text.

## Acts and codes (the Constitution model)
- Preamble as a callout; parts and chapters as `###` headings; each section a `#####` heading `Section N: Title` with the anchor `^sec-N`.
- Clauses as nested ordered lists, each with an anchor `^sec-N-1-a-i`, so a reference can land on the clause.
- Footnotes at the end for amendments; omitted text struck through; repealed acts carry a Repealed callout.

## Judgments and law reports
- Parties, bench, dates as the opening block; headnote; then numbered paragraphs written `**14.** text ^para-14` (a paragraph, never a list item or a section heading).
- Quoted statutes keep their clauses as lists (with the missing first item restored).

## Gazette notifications
- Title from the notification itself; `gazette_date`; filed by year and kind of notification.

## Library layout
`Gazette/<year>/<kind>`, `Rulings/<court>/<case type>/<year>`, `Law Reports/SCOB/<year>, issue N/<division>`, `Laws/<Acts and Ordinances | Bangladesh Code | Pakistan Code>/<year>`, `Regulatory/Bangladesh Bank/<department>/<year>`, `Publications/BLAST/<kind>`.
