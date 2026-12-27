import unittest
from unittest.mock import patch

from components.literature import (
    LiteratureSearchError,
    parse_europe_pmc_record,
    parse_openalex_record,
    search_literature,
)


class LiteratureParsingTests(unittest.TestCase):
    def test_parses_europe_pmc_metadata_and_cleans_abstract_markup(self):
        paper = parse_europe_pmc_record({
            "title": "A <i>real</i> study",
            "authorString": "A. Author, B. Researcher",
            "firstPublicationDate": "2022-04-03",
            "journalTitle": "Journal of Testing",
            "doi": "10.1234/example",
            "pmid": "123456",
            "abstractText": "<p>Results &amp; methods.</p>",
            "pubTypeList": {"pubType": ["Randomized Controlled Trial"]},
        })

        self.assertEqual(paper["title"], "A real study")
        self.assertEqual(paper["year"], 2022)
        self.assertEqual(paper["abstract"], "Results & methods.")
        self.assertEqual(paper["study_type"], "Randomized Controlled Trial")
        self.assertEqual(paper["url"], "https://doi.org/10.1234/example")
        self.assertEqual(paper["pmid"], "123456")
        self.assertEqual(paper["confidence"], "Not assessed")

    def test_rejects_malformed_paper_records(self):
        with self.assertRaises(LiteratureSearchError):
            parse_europe_pmc_record(["unexpected", "shape"])
        with self.assertRaises(LiteratureSearchError):
            parse_openalex_record(None)

    def test_parses_openalex_abstract_inverted_index(self):
        paper = parse_openalex_record({
            "title": "OpenAlex title",
            "publication_year": 2021,
            "doi": "https://doi.org/10.1234/openalex",
            "ids": {"pmid": "https://pubmed.ncbi.nlm.nih.gov/987"},
            "authorships": [{"author": {"display_name": "A. Author"}}],
            "primary_location": {"source": {"display_name": "Research Journal"}},
            "abstract_inverted_index": {"A": [0], "grounded": [2], "result": [1]},
            "type": "article",
            "id": "https://openalex.org/W123",
        })

        self.assertEqual(paper["abstract"], "A result grounded")
        self.assertEqual(paper["authors"], "A. Author")
        self.assertEqual(paper["doi"], "10.1234/openalex")
        self.assertEqual(paper["pmid"], "987")
        self.assertEqual(paper["source"], "OpenAlex")


class LiteratureSearchTests(unittest.TestCase):
    def test_search_deduplicates_and_filters_by_year_and_reported_study_type(self):
        trial = parse_europe_pmc_record({
            "title": "A study",
            "authorString": "A. Author",
            "pubYear": "2023",
            "doi": "10.1234/shared",
            "pubTypeList": {"pubType": ["Randomized Controlled Trial"]},
        })
        duplicate = parse_openalex_record({
            "title": "A study",
            "publication_year": 2023,
            "doi": "https://doi.org/10.1234/shared",
            "ids": {},
            "authorships": [],
            "primary_location": {},
            "abstract_inverted_index": {"Abstract": [0]},
            "type": "article",
        })
        old_record = parse_europe_pmc_record({
            "title": "Older study",
            "pubYear": "2018",
            "pubTypeList": {"pubType": ["Randomized Controlled Trial"]},
        })
        with patch("components.literature._search_europe_pmc", return_value=[trial, old_record]), \
                patch("components.literature._search_openalex", return_value=[duplicate]):
            response = search_literature(
                "test intervention", 2020, 2024, study_type="Clinical trial"
            )

        self.assertEqual(len(response.papers), 1)
        self.assertEqual(response.papers[0]["sources"], ["Europe PMC", "OpenAlex"])
        self.assertEqual(response.papers[0]["abstract"], "Abstract")
        self.assertEqual(response.sources_searched, ["Europe PMC", "OpenAlex"])

    def test_returns_partial_results_with_source_warning(self):
        paper = parse_europe_pmc_record({
            "title": "Retrieved study",
            "pubYear": "2022",
        })
        with patch("components.literature._search_europe_pmc", return_value=[paper]), \
                patch(
                    "components.literature._search_openalex",
                    side_effect=LiteratureSearchError("source unavailable"),
                ):
            response = search_literature("test question", 2020, 2024)

        self.assertEqual(len(response.papers), 1)
        self.assertEqual(response.sources_searched, ["Europe PMC"])
        self.assertEqual(len(response.warnings), 1)

    def test_raises_when_both_sources_fail_and_rejects_empty_query(self):
        with patch(
            "components.literature._search_europe_pmc",
            side_effect=LiteratureSearchError("unavailable"),
        ), patch(
            "components.literature._search_openalex",
            side_effect=LiteratureSearchError("unavailable"),
        ):
            with self.assertRaises(LiteratureSearchError):
                search_literature("test question", 2020, 2024)
        with self.assertRaises(ValueError):
            search_literature("   ", 2020, 2024)


if __name__ == "__main__":
    unittest.main()
