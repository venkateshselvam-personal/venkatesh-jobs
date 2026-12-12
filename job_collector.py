import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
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


def collect_jobs():

    all_jobs = []

    for location in LOCATIONS:

        for search_term in SEARCH_TERMS:

            print(f"\nSearching: {search_term} - {location}")

            try:

                jobs = scrape_jobs(
                    site_name=["indeed","linkedin","naukri"],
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