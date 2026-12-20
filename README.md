# Venkatesh Jobs — iPhone web app starter

This is a simple Progressive Web App (PWA) starter intended to be hosted as a static website and added to an iPhone Home Screen.

## Current features
- Mobile-friendly dashboard
- Links to search Naukri, LinkedIn, Indeed and Foundit
- Local application tracker
- Editable target role, experience and location profile
- Basic offline shell caching

## Job collector configuration
Edit `job_config.json` to configure target companies, locations, search terms, job sources, freshness, and collection limits. Run `python job_collector.py` from any working directory to generate `jobs.json` beside the script.

## Interactive application assistant
The optional `bot.py` CLI opens Chromium with a persistent session in `playwright-profile`. Install dependencies with `python -m pip install -r requirements.txt`, then install the browser once with `python -m playwright install chromium`. Run `python bot.py` and enter an application URL, or run `python bot.py https://example.com/application`. The blank URL option uses a tab already open in that persistent profile; otherwise it opens a blank tab.

Edit `answers.json` to add profile details and reusable answers. Salary/CTC and motivation questions are configured to always prompt. Unknown fields are highlighted while the CLI asks for an answer; use `skip` to leave a field blank or `q` to quit. The `[n]`, `[p]`, `[r]`, and `[q]` menu advances, pauses for manual review and audit logging, rescans, or quits. The assistant does not submit applications. Custom ARIA comboboxes may need site-specific keyboard/option handling; grouped radio buttons are presented together and matched against their option labels or values.

## Important limitations
This starter does **not** scrape job boards, parse resumes, or submit applications. The optional CLI uses a local persistent browser profile that you may sign into manually; it does not collect passwords or OTPs. Any automated integrations require platform-approved APIs/partner integrations, and automatic submission must only be implemented where each platform explicitly permits it.

## Publish using GitHub Pages
1. Create a new public repository named `venkatesh-jobs`.
2. Upload the contents of this folder (index.html, manifest.webmanifest, sw.js, icon.svg, README.md) to the repository root.
3. In repository Settings → Pages, choose **Deploy from a branch**, branch **main**, folder **/(root)**, then Save.
4. Wait for GitHub Pages to publish. Open the Pages URL in iPhone Safari.
5. In Safari, tap Share → Add to Home Screen.

For a project repository, the URL normally looks like `https://YOUR-USERNAME.github.io/venkatesh-jobs/`.
