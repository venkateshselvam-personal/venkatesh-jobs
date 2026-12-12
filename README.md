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

## Important limitations
This starter does **not** scrape job boards, parse resumes, connect to user accounts, or submit applications. Those capabilities require a secure backend and platform-approved APIs/partner integrations. Never share platform passwords or OTPs with this app. Automatic submission must only be implemented where each platform explicitly permits it.

## Publish using GitHub Pages
1. Create a new public repository named `venkatesh-jobs`.
2. Upload the contents of this folder (index.html, manifest.webmanifest, sw.js, icon.svg, README.md) to the repository root.
3. In repository Settings → Pages, choose **Deploy from a branch**, branch **main**, folder **/(root)**, then Save.
4. Wait for GitHub Pages to publish. Open the Pages URL in iPhone Safari.
5. In Safari, tap Share → Add to Home Screen.

For a project repository, the URL normally looks like `https://YOUR-USERNAME.github.io/venkatesh-jobs/`.
