# Numbered Code Listings

For general authoring, see @sec:basic-markdown. Numbered equations such as
@eq:weighted-score and appendix references such as @sec:build-artifacts resolve
across Markdown source files in the same document.

A numbered listing combines a fenced code block, a stable `lst:` ID, and a
plain-text caption. Refer to it with `@lst:name` in ordinary prose. For example,
@lst:application-screen shows a neutral application screen sketch.

```{#lst:application-screen .text caption="Application screen sketch"}
+----------------------------------------------------------------------------+
| DOCUMENT WORKSPACE                                              [Account]  |
+-------------------+--------------------------------------------------------+
| Navigation        | Search: [____________________________]       [Search]  |
|                   |                                                        |
| > Overview        | Document                 Status             Action    |
|   Documents       | Design report            Draft              [Open]    |
|   Settings        | Review notes             Ready              [Open]    |
|                   |                                                        |
|                   | [+ Create document]                                    |
+-------------------+--------------------------------------------------------+
```

Write the opening fence like this (the outer fence here is just an example):

````text
```{#lst:application-screen .text caption="Application screen sketch"}
...literal code or ASCII text...
```
````

@lst:indentation demonstrates indentation, repeated spaces and a blank line.
The engine preserves these features and uses a separate listing counter.

```{#lst:indentation .text caption="Indented configuration example"}
document:
    title:    Design report
    status:   draft

output:
    format:   pdf
```

A listing and its caption stay together when they can fit on one page. If the
remaining space is insufficient, they move together to the next page. Listings
longer than a full page can continue on following pages without dropping lines.

The template controls the font, font size and page margins. Wide ASCII diagrams
are neither wrapped nor shrunk automatically: a line that exceeds the available
text width causes a build error naming the listing and line. Adjust the diagram
or choose appropriate, readable template typography. Tabs use four-column stops;
spaces are preferable when sharing ASCII diagrams across editors.
