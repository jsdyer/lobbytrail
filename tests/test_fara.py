from datetime import date
from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fara


class FaraTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(Registration_number='100', Country_location_represented='CANADA',
                           Foreign_principal='Example', FP_registration_date='03/10/2025',
                           FP_termination_date='02/28/2025', Registrant_name='Filer',
                           Address_1='PRIVATE', Zip='hidden')
        self.doc = dict(REGISTRATION_NUMBER='100', FOREIGN_PRINCIPAL_COUNTRY='CANADA',
                        FOREIGN_PRINCIPAL_NAME='Example', CDATE_STAMPED='03/10/2025',
                        DOCUMENT_TYPE='Exhibit AB', URL=fara.DOCS+'100-Exhibit-AB-20250310-1.pdf')

    def test_canonical_pdf_only(self):
        row = fara.matching([self.record], [self.doc])[0]
        self.assertEqual(row, ['CANADA', '2025-03-10', '2025-02-28', '100',
                               'Example', 'Filer', '100-Exhibit-AB-20250310-1.pdf'])
        for edit in (dict(FOREIGN_PRINCIPAL_NAME='Other'), dict(FOREIGN_PRINCIPAL_COUNTRY='OTHER'),
                     dict(REGISTRATION_NUMBER='200'), dict(CDATE_STAMPED='03/11/2025'),
                     dict(DOCUMENT_TYPE='Short-Form'), dict(URL='https://other.example/filing.pdf'),
                     dict(URL=fara.DOCS+'200-Exhibit-AB-20250310-1.pdf')):
            self.assertEqual(fara.matching([self.record], [{**self.doc, **edit}])[0][-1], '')

    def test_ambiguous_links_and_duplicate_rows(self):
        docs = [self.doc, dict(self.doc, URL=fara.DOCS+'100-Exhibit-AB-20250310-2.pdf')]
        self.assertFalse(fara.matching([self.record], docs)[0][-1])
        rows = fara.matching([self.record] * 2, [self.doc])
        self.assertEqual(len(rows), 2)
        self.assertFalse(any(row[-1] for row in rows))

    def test_xml_name_and_separator(self):
        raw = '<ARCHIVE><ROW><Name>Québec, "Test" &amp; Co.</Name></ROW></ARCHIVE>'.encode('cp1252')
        self.assertEqual(list(fara.stream(raw)), [{'Name':'Québec, "Test" & Co.'}])

    def test_archive_integrity_and_fail_closed(self):
        data = json.loads(fara.OUTPUT.read_text())
        fara.validate(data)
        self.assertTrue(any(row[0]=='CANADA' and row[-1] for row in data['rows']))
        with self.assertRaises(ValueError):
            fara.validate(dict(data, rows=data['rows'][:10]))
        with self.assertRaises(ValueError):
            fara.validate(data, dict(data, count=data['count'] * 2))
        data['files'][0]['edition']='2000-01-01'
        with self.assertRaises(ValueError):
            fara.validate(data)
