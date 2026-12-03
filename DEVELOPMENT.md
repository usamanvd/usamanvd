# Profile card development

Run these from the repository with Python 3.13 or newer.

```sh
python -m pip install fonttools==4.61.0
python render_cards.py --refresh-data
python render_cards.py
```

The renderer reads `data/contributions.json`. The refresh step requests the calendar visible on the public GitHub profile and saves the daily counts. If GitHub changes the page or returns an incomplete calendar, the workflow fails and the last published cards stay available. The scheduled workflow updates the JSON and cards together.

Use a separate folder to capture the final frames without changing the main cards.

```sh
STATIC=1 python render_cards.py --output ../profile-preview/cards
```

In PowerShell, use `$env:STATIC = '1'` before running the command, then run `Remove-Item Env:STATIC` after the render. The README uses the copies in `cards/static/` when reduced motion is enabled.

The cards embed a subset of [Manrope](https://github.com/aaronbell/manrope/tree/6f81ebecdf65e4463b798cc07b16a4f8d5216917) as WOFF. The [font license](assets/OFL.txt) is included.
