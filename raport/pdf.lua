-- Filtr pandoca do raport.pdf. Budowanie (z katalogu raport/):
--   pandoc raport.md -o raport.pdf --pdf-engine=xelatex --lua-filter=pdf.lua \
--     -V lang=pl -V geometry:margin=2.2cm -V fontsize=11pt -V colorlinks=true
-- (np. w obrazie Dockera pandoc/extra). Wykres img/koszt.png to wyniki/koszt.svg wyrenderowany do PNG.
-- Pozioma linia w raport.md oddziela stronę tytułową: w PDF zaczyna nową stronę.
function HorizontalRule()
  return pandoc.RawBlock('latex', '\\newpage')
end
