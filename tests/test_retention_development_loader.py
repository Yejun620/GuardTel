"""Development-boundary and malformed-input tests using invented ZIP/CSV fixtures."""
import csv
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import numpy as np
from research import nf_ton_iot as source


class DevelopmentLoaderTests(unittest.TestCase):
    def setUp(self):
        self.cfg = source.load_config()
        row = {name: 'unused' for name in self.cfg['header']}
        row.update(PROTOCOL='6', L4_DST_PORT='443', IN_BYTES='1', OUT_BYTES='1', IN_PKTS='0', OUT_PKTS='1')
        self.row = row

    def csv_text(self, rows, header=None):
        stream = io.StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(self.cfg['header'] if header is None else header)
        writer.writerows(rows)
        return stream.getvalue()

    def values(self, **changes):
        row = dict(self.row, **changes)
        return [row[key] for key in self.cfg['header']]

    def parse(self, text, n=2):
        return source._read_development_records(io.StringIO(text, newline=''), self.cfg, n)

    def test_exact_50000_line_boundary_without_requesting_next_line(self):
        text = self.csv_text([self.values()])
        header, row = text.splitlines(keepends=True)
        consumed = []
        def stream():
            yield header
            for i in range(50000):
                consumed.append(i)
                yield row
            raise AssertionError('Attempted to read beyond development boundary')
        encoded = source._read_development_records(stream(), self.cfg, 50000)
        self.assertEqual(encoded.shape, (50000, 4))
        self.assertEqual(len(consumed), 50000)
        np.testing.assert_array_equal(encoded[[0, -1]], [[0, 4, 2, 1], [0, 4, 2, 1]])

    def test_boundary_in_middle_of_quote_does_not_consume_next_block(self):
        header = self.csv_text([])
        consumed = []
        def stream():
            for line in (header, '"unterminated\n'):
                consumed.append(line)
                yield line
            raise AssertionError('Malformed quote crossed the development bound')
        with self.assertRaisesRegex(ValueError, 'Malformed development CSV'):
            source._read_development_records(stream(), self.cfg, 1)
        self.assertEqual(len(consumed), 2)

    def test_blank_short_extra_and_multiline_records_reject(self):
        good = self.values()
        cases = [[], good[:-1], good + ['extra'], self.values(Attack='embedded\nnewline'), self.values(Attack='nul\0value')]
        for bad in cases:
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                self.parse(self.csv_text([good, bad]))
        with self.assertRaisesRegex(ValueError, 'block is short'):
            self.parse(self.csv_text([good]))

    def test_invalid_selected_fields_abort_instead_of_skipping(self):
        for change in ({'IN_BYTES': ''}, {'OUT_BYTES': '-1'}, {'IN_PKTS': '1.5'},
                       {'OUT_PKTS': 'NaN'}, {'PROTOCOL': '256'}, {'L4_DST_PORT': '65536'}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'record 1'):
                self.parse(self.csv_text([self.values(), self.values(**change)]))

    def test_excluded_labels_do_not_change_encoding(self):
        encoded = self.parse(self.csv_text([self.values(Label='', Attack='fixture one'), self.values(Label='arbitrary', Attack='fixture two')]))
        np.testing.assert_array_equal(encoded[0], encoded[1])

    def fixture(self, folder, text):
        path = folder / 'source.zip'
        blob = text.encode()
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr(self.cfg['member'], blob)
        cfg = dict(self.cfg, archive_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   member_sha256=hashlib.sha256(blob).hexdigest(),
                   publisher_member_sha1=hashlib.sha1(blob).hexdigest(),
                   physical_data_lines=len(text.splitlines()) - 1)
        return path, cfg

    def test_checksum_bound_public_loader_returns_provenance(self):
        with tempfile.TemporaryDirectory() as temp:
            # The third record is deliberately invalid; it belongs beyond the test block.
            text = self.csv_text([self.values(), self.values(IN_BYTES='3'), self.values(IN_BYTES='bad')])
            path, cfg = self.fixture(Path(temp), text)
            with patch.object(source, 'load_config', return_value=cfg), patch.object(source, 'DEVELOPMENT_ROWS', 2):
                encoded, meta = source.load_development(path)
            self.assertEqual(meta['role'], 'development')
            self.assertEqual((meta['start_row'], meta['stop_row'], meta['rows']), (0, 2, 2))
            self.assertEqual(meta['dropped_records'], 0)
            self.assertEqual(meta['archive_sha256'], cfg['archive_sha256'])
            self.assertEqual(meta['encoded_sha256'], hashlib.sha256(encoded.tobytes()).hexdigest())
            self.assertEqual(encoded[1, 2], 3)  # total bytes=4 falls in [4,8)

    def test_source_tampering_fails_before_parsing(self):
        with tempfile.TemporaryDirectory() as temp:
            path, cfg = self.fixture(Path(temp), self.csv_text([self.values()]))
            path.write_bytes(path.read_bytes() + b'tamper')
            with patch.object(source, 'load_config', return_value=cfg), patch.object(source, '_read_development_records') as parse:
                with self.assertRaisesRegex(ValueError, 'Archive checksum'):
                    source.load_development(path)
                parse.assert_not_called()

    def test_schema_mismatch_and_public_offset_rejected(self):
        wrong = self.cfg['header'].copy()
        wrong[0] = 'different'
        with self.assertRaisesRegex(ValueError, 'header'):
            self.parse(self.csv_text([self.values()], header=wrong), n=1)
        for kwargs in ({'start_row': 50000}, {'split': 'final'}, {'limit': 100000}):
            with self.subTest(kwargs=kwargs), self.assertRaises(TypeError):
                source.load_development(Path('never-opened.zip'), **kwargs)


if __name__ == '__main__':
    unittest.main()
