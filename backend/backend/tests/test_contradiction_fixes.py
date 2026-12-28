import unittest

from services.contradiction_service import _heuristic_conflict

CONFLICTS = [
    ("Witness A: Rahul was at the incident location at 8 PM on 12 January 2025.",
     "Witness B: Rahul was at home at 8 PM on 12 January 2025."),
    ("I, Rahul Sharma, state that on 12 January 2025 at approximately 8:00 PM, I was physically present at Example Market, Bengaluru.",
     "I, Rahul Sharma, state that on 12 January 2025 at approximately 8:00 PM, I was at my residence in Bengaluru."),
    ("Amit Verma was present at Example Market on 12 January 2025.",
     "Amit Verma was not present at Example Market on 12 January 2025."),
    ("The delivery incident occurred on 19 June 2023 at the agreed address.",
     "The delivery incident occurred on 21 June 2023 at the agreed address."),
]

NOT_CONFLICTS = [
    ("Payment was made on 10 January 2025.", "Court hearing on 15 January 2025."),
    ("Rahul was at the market at 8 PM on 12 January 2025.", "Rahul was at home at 11 PM on 12 January 2025."),
    ("Rahul was at the market at 8 PM on 12 January 2025.", "Rahul was at home at 8 PM on 13 January 2025."),
    ("Rahul was at the market at 8 PM on 12 January 2025.", "Priya was at home at 8 PM on 12 January 2025."),
    ("Rahul was at Example Market, Bengaluru on 12 January 2025.", "Rahul was in Bengaluru on 12 January 2025."),
    ("On 12 June 2023, Asha Mehta transferred INR 85,000 to Rohan Shah for laptops.",
     "On 03 July 2023, the court held a preliminary hearing with both parties present."),
    ("Statement recorded 14 January 2025, 11:30 AM.", "Statement recorded 14 January 2025, 12:10 PM."),
]


class ContradictionExampleTests(unittest.TestCase):
    def test_conflicting_accounts_are_flagged(self):
        for a, b in CONFLICTS:
            with self.subTest(a=a):
                self.assertTrue(_heuristic_conflict(a, b)[0])

    def test_compatible_statements_are_not_flagged(self):
        for a, b in NOT_CONFLICTS:
            with self.subTest(a=a, b=b):
                self.assertFalse(_heuristic_conflict(a, b)[0])


class FormTemplateTests(unittest.TestCase):
    def test_printed_form_options_are_not_statements(self):
        from services.contradiction_service import _sentence_units
        text = ('(1) Registered the case and took up the investigation: or (\u092f\u093e) something.\n\n'
                'Action taken: registered the case / Refused Investigation / transferred to another station.\n\n'
                'I saw the accused near the shop that evening.')
        units = _sentence_units(text, [], 'd', 'a.pdf')
        self.assertEqual([u.text for u in units], ['I saw the accused near the shop that evening.'])


if __name__ == "__main__":
    unittest.main()
