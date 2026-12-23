-- Listing semantics are installed in the body, so existing local templates do
-- not need header-includes support or a new package. Styling hooks are optional.
local listing_support = [=[
\providecommand{\docsmithlistingname}{Listing}
\providecommand{\docsmithlistingfont}{\ttfamily}
\providecommand{\docsmithlistingcaptionfont}{\normalfont}
\newcounter{docsmithlisting}
\newbox\docsmithlistingbox
\newbox\docsmithlistinglinebox
\newdimen\docsmithlistingfirstheight
\newcommand{\docsmithlistingline}[3]{%
  \setbox\docsmithlistinglinebox=\hbox{\strut #3}%
  \ifdim\wd\docsmithlistinglinebox>\linewidth
    \PackageError{docsmith}{Listing #1 line #2 exceeds text width}
      {Widen the template text area, choose a readable monospace font, or edit the source. Listings are never scaled or wrapped.}%
  \fi
  \box\docsmithlistinglinebox}
\newcommand{\docsmithlistingstart}[2]{%
  \par\begingroup
  \setbox\docsmithlistingbox=\vbox\bgroup
    \hsize=\linewidth
    \parindent=0pt\parskip=0pt
    \refstepcounter{docsmithlisting}\label{#1}%
    {\docsmithlistingcaptionfont\docsmithlistingname~\thedocsmithlisting: #2\par}%
    \nobreak
    \docsmithlistingfont
    \offinterlineskip
}
\newcommand{\docsmithlistingfirst}{%
  \egroup
  \docsmithlistingfirstheight=\dimexpr\ht\docsmithlistingbox+\dp\docsmithlistingbox\relax
  \setbox\docsmithlistingbox=\vbox\bgroup
    \unvbox\docsmithlistingbox
    \docsmithlistingfont\offinterlineskip
}
\newcommand{\docsmithlistingend}[1]{%
  \egroup
  \ifdim\docsmithlistingfirstheight>\textheight
    \PackageError{docsmith}{Listing #1 caption and first line exceed page height}
      {Shorten the caption or adjust the template typography.}%
  \fi
  \ifdim\dimexpr\ht\docsmithlistingbox+\dp\docsmithlistingbox\relax>\textheight
    \unvbox\docsmithlistingbox
  \else
    \box\docsmithlistingbox
  \fi
  \endgroup\par
}
]=]

local function literal(text)
  -- Encode every character: no TeX execution, ligatures, collapsed spaces or
  -- delimiter collisions, even when the code itself contains LaTeX commands.
  local result = {}
  local column = 0
  for _, char in utf8.codes(text) do
    if char == 9 then
      local count = 4 - column % 4
      for _ = 1, count do result[#result + 1] = "\\kern\\fontdimen2\\font " end
      column = column + count
    elseif char == 32 then
      result[#result + 1] = "\\kern\\fontdimen2\\font "
      column = column + 1
    else
      result[#result + 1] = "\\char" .. char .. "\\relax "
      column = column + 1
    end
  end
  return table.concat(result)
end

local function render_listing(element)
  if not element.identifier:match("^lst:") and element.attributes.caption == nil then
    return nil
  end
  local id = element.identifier
  local caption = element.attributes.caption
  if not id:match("^lst:[a-z0-9][a-z0-9_-]*$") then
    error("Invalid listing ID `" .. id .. "`")
  end
  if caption == nil or not caption:match("%S") then
    error("Listing `" .. id .. "` requires a nonempty caption")
  end
  local escaped_caption = pandoc.write(pandoc.Pandoc({pandoc.Plain({pandoc.Str(caption)})}), "latex")
  local result = {"\\docsmithlistingstart{" .. id .. "}{" .. escaped_caption .. "}"}
  local line_number = 0
  for line in (element.text .. "\n"):gmatch("(.-)\n") do
    line_number = line_number + 1
    if line_number > 1 then result[#result + 1] = "\\penalty0" end
    result[#result + 1] = "\\docsmithlistingline{" .. id .. "}{" .. line_number .. "}{" .. literal(line) .. "}"
    if line_number == 1 then result[#result + 1] = "\\docsmithlistingfirst" end
  end
  result[#result + 1] = "\\docsmithlistingend{" .. id .. "}"
  return pandoc.RawBlock("latex", table.concat(result, "\n"))
end

local structural_support = [=[
\providecommand{\docsmithsectionref}[1]{\autoref{#1}}
\providecommand{\docsmithsectionreflong}[1]{%
  \hyperref[#1]{\autoref*{#1} - \nameref*{#1}}}
\providecommand{\docsmithmathref}[1]{\autoref{#1}}
\makeatletter
\newcommand{\docsmithchecksection}[1]{%
  \begingroup
  \edef\docsmithcheck{\noexpand\in@{*}{\@currentHref}}%
  \docsmithcheck
  \ifin@
    \PackageError{docsmith}{Section #1 has no valid numbering}
      {Use a numbered heading and check the template secnumdepth and front matter settings.}%
  \fi
  \ifx\@currentlabel\@empty
    \PackageError{docsmith}{Section #1 has no valid numbering}{Check the template numbering settings.}%
  \fi
  \endgroup}
\makeatother
]=]

local function render_equation(element)
  local first = element.content[1]
  if first == nil or first.t ~= "Math" or first.mathtype ~= "DisplayMath" then return nil end
  local tail = pandoc.List()
  for i = 2, #element.content do tail:insert(element.content[i]) end
  local id = pandoc.utils.stringify(tail):match("^%s*{#([^}]+)}%s*$")
  if id == nil then return nil end
  if not id:match("^eq:[a-z0-9][a-z0-9_-]*$") then error("Invalid equation ID `" .. id .. "`") end
  local math = first.text:match("^%s*(.-)%s*$")
  return pandoc.RawBlock("latex", "\\begin{equation}\\label{" .. id .. "}\n" .. math .. "\n\\end{equation}")
end

local function resolve_cite(element)
  if #element.citations ~= 1 then
    return nil
  end

  local citation = element.citations[1]
  if citation.prefix ~= nil and #citation.prefix > 0 then
    return nil
  end
  if citation.suffix ~= nil and #citation.suffix > 0 then
    return nil
  end

  local id = citation.id
  if id:match("^sec:[a-z0-9][a-z0-9_-]*$") then
    return {pandoc.RawInline("latex", "\\docsmithsectionref{" .. id .. "}")}
  end
  if id:match("^eq:[a-z0-9][a-z0-9_-]*$") then
    return {pandoc.RawInline("latex", "\\docsmithmathref{" .. id .. "}")}
  end
  if id:match("^lst:[a-z0-9][a-z0-9_-]*$") then
    return {pandoc.RawInline("latex", "\\docsmithlistingname~\\ref{" .. id .. "}")}
  end
  if id:match("^fig:[a-z0-9][a-z0-9_-]*$") then
    return {
      pandoc.RawInline("latex", "\\figurename~\\ref{" .. id .. "}")
    }
  end

  if id:match("^tbl:[a-z0-9][a-z0-9_-]*$") then
    return {
      pandoc.RawInline("latex", "\\tablename~\\ref{" .. id .. "}")
    }
  end

  return nil
end

function Pandoc(document)
  if not FORMAT:match("latex") then return document end
  local has_listings = false
  local has_structural = false
  local sections = {}
  document:walk({Cite = function(element)
    for _, citation in ipairs(element.citations) do
      if citation.id:match("^sec:") then sections[citation.id] = true; has_structural = true end
      if citation.id:match("^eq:") then has_structural = true end
    end
  end})
  document = document:walk({
    Para = render_equation,
    Plain = render_equation,
    Header = function(element)
      if not sections[element.identifier] then return nil end
      if element.classes:includes("unnumbered") or not PANDOC_WRITER_OPTIONS.number_sections then
        error("Section `" .. element.identifier .. "` has no valid numbering")
      end
      return {element, pandoc.RawBlock("latex", "\\docsmithchecksection{" .. element.identifier .. "}")}
    end,
  })
  document = document:walk({
    Cite = resolve_cite,
    CodeBlock = function(element)
      local listing = render_listing(element)
      if listing then has_listings = true end
      return listing
    end,
  })
  if has_listings then document.blocks:insert(1, pandoc.RawBlock("latex", listing_support)) end
  if has_structural then document.blocks:insert(1, pandoc.RawBlock("latex", structural_support)) end
  return document
end
