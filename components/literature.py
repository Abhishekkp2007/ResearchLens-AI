"""Live literature search clients and metadata normalization."""

from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


EUROPE_PMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
OPENALEX_URL = "https://api.openalex.org/works"
MAX_QUERY_LENGTH = 500
MAX_RESULTS_PER_SOURCE = 50
REQUEST_TIMEOUT = 10
MAX_RETRIES = 1


class LiteratureSearchError(Exception):
    """Raised when no literature source can complete a search."""


@dataclass
class SearchResponse:
    papers: list
    sources_searched: list
    warnings: list


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _plain_text(value):
    if not value:
        return ""
    parser = _TextExtractor()
    parser.feed(str(value))
    return re.sub(r"\s+", " ", unescape(" ".join(parser.parts))).strip()


def _year(value):
    match = re.search(r"\b(18|19|20|21)\d{2}\b", str(value or ""))
    return int(match.group(0)) if match else None


def _normalize_pmid(value):
    if not value:
        return None
    match = re.search(r"(\d+)(?:/?(?:[?#].*)?)?$", str(value).strip())
    return match.group(1) if match else str(value).strip()


def _authors_from_europe_pmc(record):
    authors = record.get("authorString")
    if authors:
        return str(authors).strip()
    author_data = record.get("authorList") or {}
    author_list = author_data.get("author", []) if isinstance(author_data, dict) else []
    if not isinstance(author_list, list):
        author_list = []
    names = [
        " ".join(
            part for part in (
                author.get("firstName", ""),
                author.get("lastName", ""),
            ) if part
        ).strip()
        for author in author_list if isinstance(author, dict)
    ]
    return ", ".join(name for name in names if name) or "Authors not reported"


def parse_europe_pmc_record(record):
    """Convert one Europe PMC core result to the application's paper shape."""
    if not isinstance(record, dict):
        raise LiteratureSearchError("Europe PMC returned malformed paper metadata")
    journal_info = record.get("journalInfo") or {}
    if not isinstance(journal_info, dict):
        journal_info = {}
    journal_data = journal_info.get("journal") or {}
    if not isinstance(journal_data, dict):
        journal_data = {}
    journal = (
        record.get("journalTitle")
        or journal_data.get("title")
        or "Journal not reported"
    )
    doi = (record.get("doi") or "").strip() or None
    pmid = _normalize_pmid(record.get("pmid"))
    pmcid = (record.get("pmcid") or "").strip() or None
    if doi:
        url = "https://doi.org/" + doi
    elif pmid:
        url = "https://europepmc.org/article/MED/" + pmid
    elif pmcid:
        url = "https://europepmc.org/articles/" + pmcid
    else:
        url = "https://europepmc.org/"

    publication_type_data = record.get("pubTypeList") or {}
    publication_types = (
        publication_type_data.get("pubType", [])
        if isinstance(publication_type_data, dict) else []
    )
    if isinstance(publication_types, str):
        publication_types = [publication_types]
    publication_types = [str(value).strip() for value in publication_types if value]
    abstract = _plain_text(record.get("abstractText"))
    return {
        "title": _plain_text(record.get("title")) or "Title not reported",
        "authors": _authors_from_europe_pmc(record),
        "year": _year(record.get("firstPublicationDate") or record.get("pubYear")),
        "journal": _plain_text(journal) or "Journal not reported",
        "doi": doi,
        "pmid": pmid,
        "abstract": abstract or None,
        "study_types": publication_types,
        "study_type": ", ".join(publication_types) or "Not reported in source metadata",
        "source": "Europe PMC",
        "sources": ["Europe PMC"],
        "url": url,
        "domain": "Not reported",
        "sample_size": "Not extracted",
        "confidence": "Not assessed",
    }


def _abstract_from_openalex(inverted_index):
    if not isinstance(inverted_index, dict) or not inverted_index:
        return None
    indexed_words = {}
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for position in positions:
            if isinstance(position, int) and position >= 0:
                indexed_words[position] = word
    if not indexed_words:
        return None
    return " ".join(indexed_words[index] for index in sorted(indexed_words))


def _authors_from_openalex(record):
    authorships = record.get("authorships") or []
    if not isinstance(authorships, list):
        authorships = []
    names = []
    for authorship in authorships:
        if not isinstance(authorship, dict):
            continue
        author = authorship.get("author") or {}
        if isinstance(author, dict) and author.get("display_name"):
            names.append(str(author["display_name"]).strip())
    return ", ".join(name for name in names if name) or "Authors not reported"


def parse_openalex_record(record):
    """Convert one OpenAlex work to the application's paper shape."""
    if not isinstance(record, dict):
        raise LiteratureSearchError("OpenAlex returned malformed paper metadata")
    location = record.get("primary_location") or {}
    if not isinstance(location, dict):
        location = {}
    source = location.get("source") or {}
    if not isinstance(source, dict):
        source = {}
    ids = record.get("ids") or {}
    if not isinstance(ids, dict):
        ids = {}
    doi_value = record.get("doi") or ids.get("doi")
    doi = (str(doi_value).removeprefix("https://doi.org/").strip() or None)
    pmid = _normalize_pmid(ids.get("pmid"))
    abstract = _abstract_from_openalex(record.get("abstract_inverted_index"))
    work_type = record.get("type")
    study_types = [str(work_type).strip()] if work_type else []
    if doi:
        url = "https://doi.org/" + doi
    else:
        url = record.get("id") or "https://openalex.org/"
    return {
        "title": _plain_text(record.get("title")) or "Title not reported",
        "authors": _authors_from_openalex(record),
        "year": _year(record.get("publication_year")),
        "journal": _plain_text(source.get("display_name")) or "Journal not reported",
        "doi": doi,
        "pmid": pmid,
        "abstract": _plain_text(abstract),
        "study_types": study_types,
        "study_type": ", ".join(study_types) or "Not reported in source metadata",
        "source": "OpenAlex",
        "sources": ["OpenAlex"],
        "url": url,
        "domain": "Not reported",
        "sample_size": "Not extracted",
        "confidence": "Not assessed",
    }


def _request_json(url):
    last_error = None
    for attempt in range(MAX_RETRIES + 1):
        request = Request(url, headers={"User-Agent": "ResearchLensAI/1.0 (literature search)"})
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            last_error = error
            retryable = error.code == 429 or 500 <= error.code < 600
            if not retryable or attempt == MAX_RETRIES:
                raise LiteratureSearchError(
                    "Literature source returned HTTP " + str(error.code)
                ) from error
            retry_after = error.headers.get("Retry-After")
            try:
                delay = min(max(float(retry_after), 0), 3) if retry_after else 0.5
            except ValueError:
                delay = 0.5
        except (URLError, TimeoutError, OSError) as error:
            last_error = error
            if attempt == MAX_RETRIES:
                raise LiteratureSearchError("Literature source could not be reached") from error
            delay = 0.5
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise LiteratureSearchError("Literature source returned invalid JSON") from error
        time.sleep(delay)
    raise LiteratureSearchError("Literature source could not be reached") from last_error


def _search_europe_pmc(query, start_year, end_year, limit):
    api_query = f"({query}) AND FIRST_PDATE:[{start_year} TO {end_year}]"
    params = urlencode({
        "query": api_query,
        "format": "json",
        "resultType": "core",
        "pageSize": limit,
    })
    response = _request_json(EUROPE_PMC_URL + "?" + params)
    if not isinstance(response, dict) or not isinstance(response.get("resultList"), dict):
        raise LiteratureSearchError("Europe PMC returned an unexpected response")
    results = response["resultList"].get("result", [])
    if not isinstance(results, list):
        raise LiteratureSearchError("Europe PMC returned an unexpected paper list")
    return [parse_europe_pmc_record(record) for record in results]


def _search_openalex(query, start_year, end_year, limit):
    params = urlencode({
        "search": query,
        "filter": (
            f"from_publication_date:{start_year}-01-01,"
            f"to_publication_date:{end_year}-12-31"
        ),
        "per-page": limit,
        "sort": "relevance_score:desc",
    })
    response = _request_json(OPENALEX_URL + "?" + params)
    if not isinstance(response, dict) or not isinstance(response.get("results"), list):
        raise LiteratureSearchError("OpenAlex returned an unexpected response")
    return [parse_openalex_record(record) for record in response["results"]]


def _paper_key(paper):
    if paper.get("doi"):
        return "doi:" + re.sub(r"^https?://doi\.org/", "", paper["doi"].lower())
    if paper.get("pmid"):
        return "pmid:" + str(paper["pmid"])
    title = re.sub(r"\W+", " ", paper.get("title", "").lower()).strip()
    return "title:" + title


def _merge_records(records):
    merged = {}
    for paper in records:
        key = _paper_key(paper)
        if key not in merged:
            merged[key] = dict(paper)
            continue
        existing = merged[key]
        for field in ("doi", "pmid", "abstract"):
            if not existing.get(field) and paper.get(field):
                existing[field] = paper[field]
        if existing["journal"] == "Journal not reported" and paper["journal"] != "Journal not reported":
            existing["journal"] = paper["journal"]
        if existing["year"] is None:
            existing["year"] = paper["year"]
        existing["sources"] = list(dict.fromkeys(existing["sources"] + paper["sources"]))
        existing["source"] = " + ".join(existing["sources"])
        if existing["study_types"] == [] and paper["study_types"]:
            existing["study_types"] = paper["study_types"]
            existing["study_type"] = paper["study_type"]
        if existing.get("url", "").endswith("europepmc.org/") and paper.get("url"):
            existing["url"] = paper["url"]
    return list(merged.values())


def _matches_study_type(paper, selected_type):
    if selected_type == "All study types":
        return True
    reported = " ".join(paper.get("study_types", [])).lower()
    terms = {
        "Clinical trial": ("clinical trial", "randomized controlled trial", "controlled clinical trial"),
        "Systematic review": ("systematic review",),
        "Meta-analysis": ("meta-analysis", "meta analysis"),
        "Observational study": ("observational study", "cohort", "case-control", "cross-sectional"),
        "Qualitative study": ("qualitative", "interview"),
    }
    return any(term in reported for term in terms.get(selected_type, (selected_type.lower(),)))


def search_literature(query, start_year, end_year, study_type="All study types", limit=25):
    """Search Europe PMC and OpenAlex; return real records and any partial failures."""
    query = " ".join(str(query or "").split())
    if not query:
        raise ValueError("Enter a research question or keywords before searching.")
    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"Search query must be {MAX_QUERY_LENGTH} characters or fewer.")
    if not all(character.isprintable() for character in query):
        raise ValueError("Search query contains unsupported control characters.")
    current_year = time.localtime().tm_year
    if not isinstance(start_year, int) or not isinstance(end_year, int):
        raise ValueError("Publication years must be whole numbers.")
    if start_year < 1800 or end_year > current_year or start_year > end_year:
        raise ValueError("Choose a valid publication year range.")
    if not isinstance(limit, int) or not 1 <= limit <= MAX_RESULTS_PER_SOURCE:
        raise ValueError(f"Result limit must be between 1 and {MAX_RESULTS_PER_SOURCE}.")

    source_results = []
    sources_searched = []
    warnings = []
    sources = (
        ("Europe PMC", _search_europe_pmc),
        ("OpenAlex", _search_openalex),
    )
    for source_name, search_function in sources:
        try:
            source_results.extend(search_function(query, start_year, end_year, limit))
            sources_searched.append(source_name)
        except LiteratureSearchError as error:
            warnings.append(f"{source_name}: {error}")

    if not sources_searched:
        raise LiteratureSearchError(
            "All literature sources are unavailable. " + " ".join(warnings)
        )

    papers = _merge_records(source_results)
    papers = [
        paper for paper in papers
        if paper["year"] is not None
        and start_year <= paper["year"] <= end_year
        and _matches_study_type(paper, study_type)
    ]
    return SearchResponse(
        papers=papers,
        sources_searched=sources_searched,
        warnings=warnings,
    )
