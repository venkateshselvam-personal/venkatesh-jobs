import json
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import pandas as pd
import jobspy.linkedin as linkedin_module
from jobspy import scrape_jobs

# ==========================================
# VENKATESH AI JOB SEARCH AGENT
# ==========================================

COMPANIES = [
    "Microsoft",
    "Amazon",
    "Google",
    "Wells Fargo",
    "JPMorgan Chase",
    "Goldman Sachs",
    "Morgan Stanley",
    "Barclays",
    "HSBC",
    "Citi",
    "State Street",
    "FIS",
    "Oracle",
    "SAP",
    "IBM",
    "Accenture",
    "Deloitte",
    "EY",
    "PwC",
    "KPMG",
    "Capgemini",
    "Cognizant",
    "Infosys",
    "TCS",
    "Wipro",
    "HCLTech",
    "Tech Mahindra",
    "LTIMindtree",
    "DXC Technology",
    "CGI",
    "UST",
    "EPAM",
    "Virtusa",
    "Mastek",
    "ServiceNow",
    "Red Hat",
    "Eurofins",
    "Fiserv",
    "Fidelity",
    "NatWest",
    "PayPal",
    "Visa",
    "Mastercard",
    "BlackRock",
    "Northern Trust"
]

LOCATIONS = [
    "Bangalore",
    "Chennai",
    "Hyderabad"   
]

SEARCH_TERMS = [
    "Principal .NET Developer",
    "Lead .NET Developer",
    "Senior .NET Developer",
    "Technical Lead .NET",
    "Lead Software Engineer .NET",
    "Principal Software Engineer",
    "Solution Architect .NET",
    "Technical Architect .NET",
    "AI Engineer .NET",
    "AI Solutions Engineer",
    "GenAI Engineer",
    "Agentic AI Engineer",
    "RAG Engineer",
    "Senior Full Stack .NET Developer"
]

OUTPUT_FILE = Path("jobs.json")

ROLE_PATTERN = re.compile(
    r"""
    \.net|
    asp\.net|
    c#|
    lead|
    principal|
    architect|
    technical\s+lead|
    software\s+engineer|
    solution\s+architect|
    ai\s+engineer|
    genai|
    rag|
    mcp|
    microservices
    """,
    re.IGNORECASE | re.VERBOSE
)

EXCLUDE_PATTERN = re.compile(
    r"""
    java\s+developer|
    php|
    frontend|
    react\s+developer|
    angular\s+developer|
    support\s+engineer|
    desktop\s+support|
    qa\s+tester|
    manual\s+tester|
    intern|
    trainee|
    fresher
    """,
    re.IGNORECASE | re.VERBOSE
)

SKILL_KEYWORDS = [
    ".net",
    "c#",
    "asp.net core",
    "web api",
    "microservices",
    "aws",
    "docker",
    "kubernetes",
    "openshift",
    "sql server",
    "oracle",
    "azure devops",
    "github actions",
    "splunk",
    "playwright",
    "ai agent",
    "agentic ai",
    "rag",
    "retrieval augmented generation",
    "mcp",
    "model context protocol",
    "openai",
    "genai"
]


def clean(value, default=""):
    if value is None:
        return default

    try:
        if pd.isna(value):
            return default
    except:
        pass

    return str(value).strip()


def calculate_score(title, description):

    text = f"{title} {description}".lower()

    score = 0

    keywords = {
        "principal": 20,
        "architect": 18,
        "technical lead": 15,
        "lead": 12,
        "software engineer": 10,
        "ai agent": 15,
        "agentic ai": 15,
        "rag": 15,
        "mcp": 15,
        "genai": 12,
        "aws": 10,
        "microservices": 10,
        "modernization": 10,
        "openshift": 8,
        "playwright": 8,
        "splunk": 5,
        ".net": 10,
        "c#": 10
    }

    for key, value in keywords.items():
        if key in text:
            score += value

    return score


def identify_target_company(company_name):

    if not company_name:
        return False

    company_name = company_name.lower()

    return any(
        company.lower() in company_name
        for company in COMPANIES
    )


def relevant_role(title, description):

    text = f"{title} {description}"

    if EXCLUDE_PATTERN.search(text):
        return False

    if ROLE_PATTERN.search(text):
        return True

    score = sum(
        1 for skill in SKILL_KEYWORDS
        if skill.lower() in text.lower()
    )

    return score >= 3


def salary_text(row):

    minimum = row.get("min_amount")
    maximum = row.get("max_amount")
    currency = clean(row.get("currency"))

    if minimum or maximum:
        return f"{currency} {minimum} - {maximum}"

    return "Not disclosed"


def retry_after_seconds(value):
    if not value:
        return 60

    try:
        return max(0, float(value))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return 60

        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)

        return max(
            0,
            (retry_at - datetime.now(timezone.utc)).total_seconds()
        )


def scrape_linkedin(search_term, location):
    failure = {}
    original_check_status = linkedin_module.check_status

    def check_status_with_rate_limit(response):
        if response.status_code in (403, 429):
            failure["status"] = response.status_code
            failure["retry_after"] = response.headers.get("Retry-After")
        original_check_status(response)

    linkedin_module.check_status = check_status_with_rate_limit

    try:
        jobs = scrape_jobs(
            site_name=["linkedin"],
            search_term=search_term,
            location=location,
            results_wanted=50,
            hours_old=168,
            country_indeed="India"
        )
    finally:
        linkedin_module.check_status = original_check_status

    return jobs, failure


def collect_jobs():

    all_jobs = []
    linkedin_blocked = False

    for location in LOCATIONS:

        for search_term in SEARCH_TERMS:

            print(f"\nSearching: {search_term} - {location}")

            try:

                jobs = scrape_jobs(
                    site_name=["indeed","naukri"],
                    search_term=search_term,
                    location=location,
                    results_wanted=50,
                    hours_old=168,
                    country_indeed="India"
                )

                if jobs is None or jobs.empty:
                    continue

                for _, row in jobs.iterrows():

                    title = clean(row.get("title"))
                    description = clean(row.get("description"))
                    company = clean(row.get("company"))
                    job_url = clean(row.get("job_url"))

                    if not title or not job_url:
                        continue

                    if not relevant_role(
                        title,
                        description
                    ):
                        continue

                    score = calculate_score(
                        title,
                        description
                    )

                    job = {
                        "title": title,
                        "company": company,
                        "location": clean(
                            row.get("location")
                        ),
                        "salary": salary_text(row),
                        "source": clean(
                            row.get("site")
                        ),
                        "url": job_url,
                        "score": score,
                        "target_company":
                            identify_target_company(
                                company
                            ),
                        "date_posted":
                            clean(
                                row.get("date_posted")
                            )
                    }

                    all_jobs.append(job)

                time.sleep(2)

            except Exception as ex:
                print(ex)

        if not linkedin_blocked:
            linkedin_term = "Senior .NET Developer AI Engineer"
            print(f"\nSearching LinkedIn: {linkedin_term} - {location}")

            try:
                linkedin_jobs, failure = scrape_linkedin(
                    linkedin_term,
                    location
                )

                if failure.get("status") == 429:
                    delay = retry_after_seconds(failure.get("retry_after"))
                    print(f"LinkedIn returned 429; waiting {delay:g} seconds before one retry.")
                    time.sleep(delay)
                    linkedin_jobs, failure = scrape_linkedin(
                        linkedin_term,
                        location
                    )

                if failure.get("status") in (403, 429):
                    print(
                        f"LinkedIn returned {failure['status']}; "
                        "skipping LinkedIn for the rest of this run."
                    )
                    linkedin_blocked = True
                elif linkedin_jobs is not None and not linkedin_jobs.empty:
                    for _, row in linkedin_jobs.iterrows():
                        title = clean(row.get("title"))
                        description = clean(row.get("description"))
                        company = clean(row.get("company"))
                        job_url = clean(row.get("job_url"))

                        if not title or not job_url or not relevant_role(
                            title,
                            description
                        ):
                            continue

                        all_jobs.append({
                            "title": title,
                            "company": company,
                            "location": clean(row.get("location")),
                            "salary": salary_text(row),
                            "source": clean(row.get("site")),
                            "url": job_url,
                            "score": calculate_score(title, description),
                            "target_company": identify_target_company(company),
                            "date_posted": clean(row.get("date_posted"))
                        })

            except Exception as ex:
                print(f"LinkedIn search failed: {ex}")
                linkedin_blocked = True

    unique_jobs = {}

    for job in all_jobs:
        unique_jobs[job["url"]] = job

    final_jobs = list(unique_jobs.values())

    final_jobs.sort(
        key=lambda x: (
            x["score"],
            x["target_company"]
        ),
        reverse=True
    )

    return final_jobs


def save_jobs(jobs):

    data = {
        "updated_at":
            datetime.now(
                timezone.utc
            ).isoformat(),
        "total_jobs":
            len(jobs),
        "jobs":
            jobs
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print(
        f"\nSaved {len(jobs)} jobs to jobs.json"
    )


def main():

    jobs = collect_jobs()

    save_jobs(jobs)


if __name__ == "__main__":
    main()