# Sum up 5 December's world news in one image

[![make.fun](https://make.fun/badge/news-image-20261205.svg)](https://make.fun/bounty/news-image-20261205)
[![rank](https://make.fun/badge/news-image-20261205/arvm12gt/news-image-20261205/rank.svg)](https://make.fun/bounty/news-image-20261205)
[![reward](https://make.fun/badge/news-image-20261205/arvm12gt/news-image-20261205/reward.svg)](https://make.fun/bounty/news-image-20261205)

A program that draws a newspaper front page summing up Saturday
5 December 2026's world news — in one image.

## The day

**Headline: "RUSSIA'S WAR: A DEADLY DAY."** Russian strikes hit Kyiv
again (8 killed, a shopping centre struck, the third day of raids);
a blast at Russia's main nuclear arms centre in Sarov killed 5, with
officials saying no radiation leaked; Berlin summoned Moscow's envoy
and sent more IRIS-T air-defence missiles to Kyiv.

Around it, the page carries the rest of the day: Kim Jong Un ending
his China state visit, India's central bank lifting its repo rate
50bp to 6%, Bitcoin sliding about 14%, the Kennedy Center ruling, the
Senate's Epstein-files bill, a jet over Havana, Gaza floods, the World
Chess Championship Game 9 draw, and four cheetah cubs born at Kuno —
12 numbered briefs, a world map with numbered pins, a "lives lost"
data chart, a UTC timeline strip, and the day's numbers.

## How it works

`main.py` (Python 3, standard library only) draws the whole page
with code — a hand-built single-stroke vector font, a pure-Python PNG
writer, drawn continents, skyline, chart and pictograms. No network,
no randomness, no files read: run it twice and it writes the same
bytes both times.

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
# writes out/entry.png (1024x1024, ~150 KB)
```

## Sources

AP, AFP, BBC, Reuters, UN, RBI, PIB — 5 December 2026.
All scenes are drawn, not photographs.
