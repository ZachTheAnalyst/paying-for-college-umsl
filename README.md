# Paying for College at UMSL

Community Advocacy Project for ENGL 1100 (Fall 2026).

## Publish on GitHub Pages
1. Create a public repo named `student-debt-stl`.
2. Upload every file in this folder to the repo root.
3. Settings → Pages → Source: "Deploy from a branch" → Branch: `main` / root → Save.
4. Site goes live at `https://<your-username>.github.io/student-debt-stl/` within a minute or two.

## Editing
- Every yellow dashed box marked TODO is a placeholder. Delete it once the section is filled in.
- Colors live at the top of `style.css` (`--accent`, `--gold`).

## Updating the survey charts
1. In the responses Google Sheet: File → Download → Comma-separated values (.csv).
2. `pip install plotly` (once)
3. `python update_data.py "path/to/the.csv"`
4. Upload the changed `index.html` and `data.html` to GitHub.

## Updating the FRED charts
1. `python update_fred.py` (needs internet; downloads straight from FRED, no API key)
2. Upload the changed `data.html` to GitHub.
Series used: SLOAS (student loans), CUSR0000SEEB (tuition, school fees & childcare CPI), CPIAUCSL (all-items CPI).
