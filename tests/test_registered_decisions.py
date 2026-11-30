"""Preserve public register checks independent of private teaching proposals."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "S-199": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-568/pdf/USREPORTS-568-251.pdf",
        "title": "GUNN et al. v. MINTON",
        "pages": 15,
        "bytes": 280692,
        "sha256": "59f7f2eafe389d3c600579cf62e3d9480d02d351a3aa4a2a59fc375c4cd06c27",
        "decided": "Decided February 20, 2013"
    },
    "S-200": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-522/pdf/USREPORTS-522-470.pdf",
        "title": "RIVET et al. v. REGIONS BANK OF LOUISIANA et al.",
        "pages": 9,
        "bytes": 210600,
        "sha256": "76548930844b727d53c131ae7c3c876ec76f5b74061dde3aa3a9d09b64114f5d",
        "decided": "Decided February 24, 1998"
    },
    "S-201": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-546/pdf/USREPORTS-546-81.pdf",
        "title": "LINCOLN PROPERTY CO. et al. v. ROCHE et ux.",
        "pages": 14,
        "bytes": 264323,
        "sha256": "a85c6a15e6a8cd6cb91df1d3fbc6193143519f22ef2d034521dbf6c221ef6353",
        "decided": "Decided November 29, 2005"
    },
    "S-202": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-519/pdf/USREPORTS-519-61.pdf",
        "title": "CATERPILLAR INC. v. LEWIS",
        "pages": 18,
        "bytes": 231884,
        "sha256": "dabc1c8032d02b04852d3acf752f5aa0b6cbfe500ea27dfa7f07272b1f5dd845",
        "decided": "Decided December 10, 1996"
    },
    "S-203": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-211/pdf/USREPORTS-211-149.pdf",
        "title": "LOUISVILLE AND NASHVILLE RAILROAD COMPANY v. MOTTLEY.",
        "pages": 6,
        "bytes": 1205793,
        "sha256": "e0660c03948c802ce4cf2cc0cbc87633e73eb15992e5f77f0af851cd3b32bfe9",
        "decided": "Decided November 16, 1908"
    },
    "S-204": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-541/pdf/USREPORTS-541-567.pdf",
        "title": "GRUPO DATAFLUX v. ATLAS GLOBAL GROUP, L. P., et al.",
        "pages": 33,
        "bytes": 288283,
        "sha256": "f6f69c5508e821545c7a264143742276000978b7f4672df0d3744761322f2f72",
        "decided": "Decided May 17, 2004"
    },
    "S-205": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-490/pdf/USREPORTS-490-826.pdf",
        "title": "NEWMAN-GREEN, INC. v. ALFONZO-LARRAIN et al.",
        "pages": 18,
        "bytes": 3432810,
        "sha256": "004f3264a9111439922782e9e6d99b8ec4129fde3bff987d77bc3bf45ca41c63",
        "decided": "Decided June 12, 1989"
    },
    "S-206": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-235/pdf/USREPORTS-235-561.pdf",
        "title": "GILBERT, ADMINISTRATOR OF SELLECK, v. DAVID, ADMINISTRATRIX OF SELLECK.",
        "pages": 11,
        "bytes": 1110790,
        "sha256": "5e8253b88adc45139db4ae22692b695647fe30f078dcc80f1f5117932e6cdc5f",
        "decided": "Decided January 5, 1915"
    },
    "S-207": {
        "url": "https://www.govinfo.gov/content/pkg/USREPORTS-494/pdf/USREPORTS-494-185.pdf",
        "title": "CARDEN et al. v. ARKOMA ASSOCIATES",
        "pages": 25,
        "bytes": 4610138,
        "sha256": "f0814dc690276f4f4181c499e65922b1c7c05366d53aeb30bf7015f4357579c8",
        "decided": "Decided February 27, 1990"
    }
}


# Each pin also covers the retrieval time, page-reading notes and remaining limits.
RECORD_SHA256 = {
    "S-199": "56859805d39ff99b4a299ae7de874cc095893df8c8a851ba8182e6d4c1c98784",
    "S-200": "b6db33ebc648a145324e6ea6f79db66d72c603ce26e4577a9e9e7273ba9afa02",
    "S-201": "3cf006b9c7803bee7183e44a710fc647e615a02b9e6add284bf31058c1256d5d",
    "S-202": "076f62aab2b9d2e4c25ff9a73a0cc69d2e5ef444cee03956322560116126f37c",
    "S-203": "c97f740e2c8a68c246391abc71cb46811be45469467f69d1130387d842f863b6",
    "S-204": "0fac018dd4f241a7eb75a9171d543fea4169c958523a0f290abcaa4e95859f88",
    "S-205": "aa0751421f1aa191149d8704a2a075051fa2d2e7aac75ab1ab90818e6769d0d6",
    "S-206": "612a61e8177dd0e66827c76eecfc1485e4ab58eb92e458f6b017f97d83e9d958",
    "S-207": "ff5272d7642fc087a9e70527d6096b49ec7fa283eb76d86ef90d0579bca5890a"
}


class RegisteredDecisions(unittest.TestCase):
    def test_survey_matches_the_nine_reviewed_source_records(self):
        register = json.loads((ROOT / "docs/federal-sources.json").read_text(encoding="utf-8"))
        records = {row["id"]: row for row in register["sources"]}
        for key, expected in SOURCES.items():
            with self.subTest(source=key):
                row = records[key]
                encoded = json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8")
                self.assertEqual(hashlib.sha256(encoded).hexdigest(), RECORD_SHA256[key])
                for field in ("url", "title", "pages", "bytes", "sha256"):
                    self.assertEqual(row[field], expected[field])
                self.assertEqual(row["date_printed"], expected["decided"])
                self.assertEqual((row["title_source"], row["issuer"], row["format"]),
                                 ("face", "U.S. Reports (GPO)", "pdf"))
                self.assertEqual((row["date_kind"], row["read_extent"], row["legally_reviewed_at"]),
                                 ("decision_date", "full", None))
