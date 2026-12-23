# Public report artwork

**Sizes, December 23, 2026.** The files here are 640 px wide copies for the pages.
The full-size files described below are in `../originals/report-art/`. To add or
change artwork, put the full-size file there and run
`python assets/resize_images.py`.

## Council and contract icons — November 4, 2026

`cityhall.webp` (civic building, agenda and search) and `govcontracts.webp`
(contract, briefcase and coins) replace the last two default graphics among
visible homepage reports. Both report headers reuse the same decorative images.
Generated with built-in image_gen, using `member-spending.webp` as a style
reference; exact prompts are in `council-contracts-prompts.json`. Transparent
1774 × 887 PNGs were converted to lossless WebP with alpha preserved and no
resizing. Hidden reports retain their existing artwork and visibility.

Checks: 18 page/width/theme cases (homepage and two reports; 390/1280px;
light/dark/colour-blind). Images loaded, stayed within the viewport and had
empty decorative alt text; no page overflow. Header screenshots reviewed.
Report scripts, IDs and data remain unchanged. These are artwork checks only.

Approved visual direction: the wealth page's design 2, extended to the other
eleven reports visible on the homepage. Navy outlines, white interiors, teal and
amber fills. All illustrations are decorative, qualitative imagery; none encodes
an actual result, statistic, map boundary or official agency/league logo.

## Files and scope

`manifest.json` records the eleven report pages, homepage report IDs, illustration
files and 59 section-label assignments. `prompts.json` contains the exact shared
prompt and all eleven subject briefs. Created with built-in image generation
using the approved design B board as a style reference. Generated transparent
PNGs were converted to lossless WebP without resizing or content edits; their
original files remain in the Codex generated-images directory.

`lightning.svg` is a hand-drawn amber bolt with a navy outline, used for the
weather report's lightning heading instead of the general weather illustration.
Six additional SVG section icons follow the same navy/teal/amber palette:
`bus.svg` for fares, `houses.svg` for housing delivery, `shield.svg` for safety,
`camera.svg` for road enforcement cameras, `stadium.svg` for Lansdowne and
`snow-rain.svg` for the precipitation shift. These simple vector drawings replace
general report illustrations or chart icons where a specific topic is clearer.

| Asset | Report |
|---|---|
| promises.webp | Sutcliffe's 2022 promises |
| budget.webp | Ottawa budget |
| courts.webp | Ottawa court outcomes |
| police.webp | OPS complaints and discipline |
| traffic.webp | How Ottawa really moves |
| ottawa-elections.webp | Ottawa ward elections |
| ontario-elections.webp | Ontario election scenarios |
| road-safety.webp | Vehicle–pedestrian impact calculator |
| mortgage.webp | Mortgage affordability calculator |
| hockey.webp | PWHL dashboard entry page |
| weather.webp | Ottawa climate dashboard |

The shared style is `../report-art.css`, loaded after each page's own styles.
Existing header copy sits in `.ov-report-copy` beside one `.ov-report-art` image.
The mortgage header lives inside the scrollable results column, preserving the
calculator's full-height input/results layout. Homepage cards reuse each report's
illustration through the existing `artwork` property. The wealth page retains its
approved assets and styles. Player/team detail pages and hidden reports are
outside this homepage-report rollout.

Section labels use decorative CSS backgrounds and an empty pseudo-element, so
dynamic `.textContent` updates retain the icon without changing accessible
heading names. Reused chart/history/clipboard icons live in `../../Wealth/assets/`;
domain-specific labels reuse their report illustration. No executable report
scripts, element IDs, data files or formulas were changed. Light image panels
keep navy outlines legible in light, dark and colour-blind themes.

## Checks — October 31, 2026

- All eleven images have actual transparency; all new asset references exist.
- All eleven reports compared to their previous HTML at 1280px and 390px:
  same controls after asynchronous loading, no added page overflow. PWHL's
  initial loading frame was rechecked after its app became visible.
- Every report checked at phone width in dark and colour-blind themes; report
  artwork loads and all 59 section markers remain present.
- Existing court-page overflow at phone width and the existing narrow homepage
  topbar overflow were observed in the baseline and were not expanded by this
  artwork change. Internal table/chart scrolling remains page-owned.
- Impact-speed changes update risk; mortgage rate + Calculate updates results;
  traffic navigation retains the dynamic section heading/icon; hockey season
  selection and the ward search work. All 12 homepage cards have illustrations.
- Original report scripts and element IDs compare unchanged against the previous
  commit. No data or collector files modified. Syntax/link/whitespace checks pass.

These checks verify the artwork integration and representative interactions;
they are not a new audit of each report's underlying data or mathematical model.

## New report icons — November 2, 2026

Education uses an original code-native school SVG (`../../Education/assets/school.svg`)
in the same navy/teal/amber palette for its header and homepage card. It is decorative;
no chart values or official school emblems appear in the artwork.

Healthcare now has a matching hospital/bed/funding illustration in `healthcare.webp`,
generated with built-in image generation using the exact prompt and style reference
in `healthcare-prompts.json`. The original PNG remains in Codex generated images;
the project WebP preserves its exact RGBA pixels. Seven original code-native SVG
section icons live in `../../Healthcare/assets/icons/`. Shared CSS keeps all artwork
decorative. Header and markers passed nine width/theme checks (320/390/1240px;
light/dark/colour-blind), without page overflow; homepage card loading verified.

Three matching transparent illustrations extend the existing navy/teal/amber set:

| Asset | Pages |
|---|---|
| member-spending.webp | MP & MPP spending |
| bc-elections.webp | BC 2026 preliminary and the 2024 final archive |
| alberta-elections.webp | Alberta 2023 election scenarios |

Created with built-in image generation. Exact prompts are in
`new-pages-prompts.json`. Original transparent PNGs remain in the Codex generated-images
directory. Project WebP files preserve every RGBA pixel (lossless, exact conversion;
no crop or resize). Header illustrations are decorative (`alt=""`); homepage cards
reuse the same assets. Mountain/coast and wheat motifs distinguish the election
reports without implying official maps, election results or party affiliations.


Checks: the four report pages passed 24 page/width/theme combinations at 1280px
and 390px (light, dark and colour-blind); every icon loaded, remained in bounds
and added no page overflow. The three homepage cards were checked in six
width/theme combinations. Homepage phone-header overflow is unchanged from the
fully loaded pre-change index.html at the same URL (456px document at a 390px
viewport); the new card images themselves remain in bounds. Report scripts,
control IDs and all data/formulas remain unchanged. These are artwork checks,
not a new audit of election or expenditure data.
