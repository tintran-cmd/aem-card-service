# aem-card-service

FastAPI service that composes a 1050x613 guideline card: the AI illustration on
one side, the headline/subtitle/logo on the other.

## `POST /card`

```json
{
  "image_url": "https://.../illustration.png",
  "headline": "Anatomy of an on-chain transaction",
  "subtitle": "Which fields actually matter for bookkeeping",
  "variant": "auto",
  "labels": ["ON-CHAIN", "TOKEN SWAP", "FEES"]
}
```

- `variant`: `auto` | `dark` | `light`. `auto` picks the variant with the better
  text contrast.
- `labels`: optional short chips drawn inside the visual zone, at most 3 are
  useful. They are drawn by `card_composer.draw_labels` with the real font, so
  the illustration itself stays text-free. A label that cannot fit the zone is
  dropped rather than clipped.

Response includes `image_url` plus metrics: `canvas`, `variant`,
`headline_lines`, `labels_drawn`, `logo_aligned_with_copy`, `text_contrast`,
`visual_zone`, `geometry_problems`.

## Guarantees

- The headline is downscaled (72 px down to 36 px) to fit. If it still does not
  fit, composition raises `CardGeometryError` instead of publishing an
  ellipsized headline.
- The visual zone never overlaps the copy column; a violation raises
  `CardGeometryError`.

## Tests

```sh
python test_card.py --local       # legacy definition card
python test_card.py --composer    # composer invariants: labels, variants, long headline
python test_card.py --remote URL  # deployed service
```
