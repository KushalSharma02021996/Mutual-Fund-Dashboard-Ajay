# Ajay Kumar Sharma - hosted MF dashboard

## Deployment (GitHub Pages)
1. Create a GitHub repository, upload all files **including `.github/workflows/daily.yml`** (use Git or upload the extracted directory).
2. In `scheme_codes.csv`, fill in the correct **mfapi.in scheme code** for each fund and enter `yes` only after verifying the API `meta.scheme_name` is the exact **Regular Growth** scheme. Unmapped funds stay at the 18 Dec 2026 snapshot. Do not map Direct or IDCW plans.
3. In repository Settings > Pages, set Source to **GitHub Actions**. Under Actions, run **Refresh NAV and publish dashboard** manually once. The workflow runs at 09:00 IST Mon-Sat thereafter; NAV may not yet be published at that time. Adjust cron if needed.
4. Share the GitHub Pages URL shown in the workflow deployment.

## Important
- This package **does not automatically map all 251 schemes**: scheme codes must be verified first. The dashboard clearly distinguishes refreshed from historical rows.
- Historical NAV returns are recalculated on calendar-day annualization. For periods under one year, 1Y remains unavailable; missing history remains blank. Since-inception NAV history may begin later than original scheme inception. Confirm before using externally.
- `nav_updates.json` is committed only after at least one successful fetch. On an API error the last successful values remain, with the displayed last-success date. Monitor Actions failures.
- AUM and benchmark columns are **not** refreshed by this NAV job; they remain the 18 Dec 2026 source snapshot. No guarantee of same-day NAV.
- NAV API: https://www.mfapi.in/docs/ ; official AMFI: https://www.amfiindia.com/net-asset-value
- GitHub Pages: https://docs.github.com/en/pages/quickstart
- Public pages expose the distributor name, photo, phone and email embedded in HTML.
