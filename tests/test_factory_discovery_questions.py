"""Generic discovery coverage tests; no scenario-specific rules or hidden answers."""
import unittest
from harness.factory_discovery import _planned_questions


class DiscoveryQuestionCoverageTests(unittest.TestCase):
    def test_each_stakeholder_gets_normal_exception_authority_and_recovery_questions(self):
        people=[{"id":"p1","role":"operations"},{"id":"p2","role":"finance"},
                {"id":"p3","role":"technology"},{"id":"p4","role":"delivery"}]
        questions=_planned_questions({"questions":[]},people)
        self.assertEqual(len(questions),20)
        for person in people:
            own=[row["question"].lower() for row in questions if row["persona_id"]==person["id"]]
            self.assertEqual(len(own),5)  # one role opener plus four coverage dimensions
            self.assertTrue(any("normal workflow" in q and "systems" in q for q in own))
            self.assertTrue(any("exceptions" in q and "conflicting" in q for q in own))
            self.assertTrue(any("approval" in q and "authority" in q for q in own))
            self.assertTrue(any("retries" in q and "recovery" in q for q in own))

    def test_discovery_questions_remain_bounded_and_deduplicated(self):
        people=[{"id":f"p{i}","suggested_questions":["What are the rules?","What are the rules?"]} for i in range(20)]
        plan={"questions":[{"persona_id":f"p{i}","question":"What are the rules?"} for i in range(20)]}
        questions=_planned_questions(plan,people,limit=60)
        self.assertLessEqual(len(questions),60)
        self.assertEqual(len({(row["persona_id"],row["question"].casefold()) for row in questions}),len(questions))
        self.assertEqual({row["persona_id"] for row in questions},set(person["id"] for person in people))

    def test_followups_are_specific_and_within_question_contract(self):
        questions=_planned_questions({"questions":[]},[{"id":"owner","role":"owner"}])
        for question in questions:
            self.assertTrue(question["question"].strip())
            self.assertLessEqual(len(question["question"]),500)
            self.assertEqual(question["persona_id"],"owner")

    def test_one_model_question_per_person_does_not_replace_completeness_dimensions(self):
        people=[{"id":"ops","role":"operations"},{"id":"finance","role":"finance"}]
        plan={"questions":[{"persona_id":row["id"],"question":"What is your top priority?"} for row in people]}
        questions=_planned_questions(plan,people)
        for person in people:
            own=[row["question"].lower() for row in questions if row["persona_id"]==person["id"]]
            self.assertEqual(len(own),5)
            self.assertTrue(any("normal workflow" in question for question in own))
            self.assertTrue(any("exceptions" in question for question in own))
            self.assertTrue(any("approval" in question for question in own))
            self.assertTrue(any("retries" in question for question in own))


if __name__=="__main__":unittest.main()
