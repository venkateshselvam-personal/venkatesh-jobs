# Venkatesh Jobs Project

## Overview

Venkatesh Jobs is a personal job-search dashboard for senior .NET, cloud, and AI engineering roles. It collects job listings, filters and scores relevant roles, and presents them in a browser-based interface.

The preferred locations are:

- Bangalore
- Chennai
- Hyderabad

## Main Files

- `index.html` — Main PWA dashboard and user interface.
- `job_collector.py` — Collects, filters, scores, deduplicates, and saves job listings.
- `job_config.json` — Stores search terms, locations, sources, and collector settings.
- `jobs.json` — Generated job-feed data consumed by the dashboard.
- `sw.js` — Service worker for PWA behavior and caching.
- `manifest.webmanifest` — Progressive Web App metadata.
- `README.md` — Basic project documentation.
- `requirements.txt` — Python dependencies.
- `sources/logo/` — Source and portal logos.
- `documents/` — Resume and supporting documents.
- `companies.json` — Target-company data.

## Job Sources

Configured sources:

- Naukri
- Indeed
- LinkedIn

Naukri Gulf is included as an external portal link in the dashboard. It is not currently collected into `jobs.json` because the JobSpy library does not provide a supported Naukri Gulf scraper.

## Collector Workflow

1. Reads configuration from `job_config.json`.
2. Searches each configured role for each preferred location.
3. Scrapes regular sources separately from Naukri.
4. Uses `fetch_description=True` and plain-text descriptions for Naukri listings.
5. Filters listings by title, URL, role relevance, and description requirements.
6. Calculates relevance scores and identifies target companies.
7. Deduplicates listings by job URL.
8. Sorts listings by score and target-company status.
9. Writes the final data to `jobs.json`.

Naukri descriptions are used in matching, and Naukri rows do not require the description-based `.NET` gate used for some other sources.

## Dashboard Features

- Keyword filtering
- Location filtering
- Source filtering
- Source counts and percentage summaries
- Target-company highlighting
- Local saved-job storage
- Application-status tracker
- Application-email preparation
- Gmail draft creation
- Resume PDF viewing and download
- Direct job-portal searches
- Automatic loading of `jobs.json`

## Data Storage

`jobs.json` contains:

- `updated_at` — UTC collection timestamp
- `total_jobs` — Number of deduplicated jobs saved by the collector
- `jobs` — Job records

Browser-only records are stored in local storage:

- Saved jobs
- Application tracker entries
- User profile settings

## Applying to Jobs

The **Apply on company site** button opens the job URL in a new tab and also saves the job locally. The job remains in the matching-jobs list after it is saved.

The **Prepare application** button creates an application email using the user's profile and job details. It does not submit the application automatically.

## Current Feed

A recent collection run generated 354 jobs:

- Naukri: 309
- Indeed: 45
- LinkedIn: Skipped because LinkedIn returned HTTP 429

Some network/DNS failures were reported for Chennai and Hyderabad during the collection run.

## Known Limitations

- LinkedIn may block automated collection with HTTP 429 responses.
- Naukri Gulf cannot currently be collected through JobSpy.
- Network, proxy, DNS, and source API failures can reduce job counts.
- Saved jobs and application records are browser-specific and are not synchronized between devices.
- Opening an external portal or company page does not submit an application.
