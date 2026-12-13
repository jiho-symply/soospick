"""Date expression boundaries, relative anchors and natural Korean particles."""

import unittest

from data.wording import date_phrases, request_text, shift_text


class WordingTests(unittest.TestCase):
    def test_single_date_weekday_and_receipt_anchor(self):
        forms = date_phrases(['2027-02-10'], '2027-02-09')
        self.assertIn('2월 10일(수요일)', forms)
        self.assertIn('내일', forms)
        self.assertNotIn('오늘', forms)
        self.assertNotIn('모레', forms)
        self.assertIn('모레', date_phrases(['2027-02-10'], '2027-02-08'))
        self.assertFalse({'오늘', '내일', '모레'} & set(date_phrases(['2027-02-10'], '2027-02-01')))

    def test_range_includes_both_endpoints(self):
        forms = date_phrases(['2027-02-11', '2027-02-12', '2027-02-13'], '2027-02-10')
        self.assertIn('11일부터 13일까지', forms)
        self.assertIn('11일, 12일, 13일', forms)
        self.assertIn('내일부터 3일간', forms)
        self.assertIn('내일부터 사흘간', forms)
        self.assertNotIn('오늘부터 사흘간', forms)

    def test_sparse_dates_never_become_contiguous(self):
        self.assertEqual(date_phrases(['2027-02-11', '2027-02-13'], '2027-02-10'),
                         ['11일, 13일'])

    def test_cross_month_keeps_each_month(self):
        self.assertEqual(date_phrases(['2027-02-28', '2027-03-01'], '2027-02-28'),
                         ['2월 28일, 3월 1일'])

    def test_malformed_date_sequences_are_rejected(self):
        for dates in ([], ['2027-02-11', '2027-02-11'], ['2027-02-12', '2027-02-11']):
            with self.subTest(dates=dates), self.assertRaises(ValueError):
                date_phrases(dates, '2027-02-10')

    def test_particles_follow_the_date_expression(self):
        # Locate the same sentence under different date values, independently
        # of which wording the stable selector happens to choose first.
        for when, expected in [('내일', '내일은'), ('모레', '모레는'),
                               ('11일부터 13일까지', '11일부터 13일까지는')]:
            texts = [request_text('day_off', i, when=when) for i in range(100)]
            self.assertTrue(any(t.startswith(expected + ' 가능하면') for t in texts))
            self.assertFalse(any(when + '은' in t for t in texts) if when != '내일' else False)

    def test_day_and_early_never_share_ambiguous_d_alias(self):
        for shift, label in [('Early', '얼리'), ('Day', '데이')]:
            forms = {shift_text(shift, label, i) for i in range(100)}
            self.assertEqual(forms, {label, shift, f'{label}({shift})', f'{shift}({label})'})
            self.assertNotIn('D', forms)


if __name__ == '__main__':
    unittest.main()
