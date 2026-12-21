import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from harness.factory_gate import FixtureWorld
from harness.factory_pipeline import Pipeline,eligible_read_fixture_requests,validate_fixture_repair
from harness.store import Store
from harness.factory_records import Records
from harness.factory_validation import ValidationError

SCHEMAS={
 "helpdesk_get_ticket":{"type":"object","properties":{"ticket_id":{"type":"string"}}},
 "payments_refund":{"type":"object","properties":{"idempotency_key":{"type":"string"}}}
}
SUITE={"rule_ids":["R1"],"tests":[
 {"id":"case1","rule_ids":["R1"],"events":[{"kind":"ticket.created","payload":{"ticket_id":"T1"}}],"fixtures":[],"required_calls":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}}]},
 {"id":"case2","rule_ids":["R1"],"events":[{"kind":"ticket.created","payload":{}}],"fixtures":[],"forbidden_tools":["payments_refund"]},
 {"id":"case3","rule_ids":["R1"],"events":[{"kind":"ticket.created","payload":{}}],"fixtures":[],"required_calls":["helpdesk_get_ticket"]}
]}
REQUESTS=[{"test_id":"case1","tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}}]

class ExaminerFixtureRepairTests(unittest.TestCase):
 def test_missing_fixture_is_reported_without_exposing_fixture_data(self):
  world=FixtureWorld([])
  with self.assertRaisesRegex(ValueError,"fixture_not_provided"):
   world.call("helpdesk_get_ticket",{"ticket_id":"T1"})
  self.assertEqual(world.missing,[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}}])

 def test_only_schema_valid_read_calls_are_repairable(self):
  requests=REQUESTS+[{"test_id":"case1","tool":"payments_refund","arguments":{"idempotency_key":"k"}},
                     {"test_id":"case1","tool":"orders_get","arguments":{}}]
  self.assertEqual(eligible_read_fixture_requests(requests,SCHEMAS),REQUESTS)

 def test_repair_may_add_only_requested_read_fixture(self):
  repaired=copy.deepcopy(SUITE)
  repaired["tests"][0]["fixtures"].append({"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"},"response":{"ticket_id":"T1","text":"Help"}})
  self.assertIs(validate_fixture_repair(SUITE,repaired,{"R1"},SCHEMAS,REQUESTS),repaired)

 def test_repair_rejects_unrequested_or_ungrounded_fixture(self):
  for args in ({"ticket_id":"invented"},{"ticket_id":"T2"}):
   with self.subTest(args=args):
    repaired=copy.deepcopy(SUITE)
    repaired["tests"][0]["fixtures"].append({"tool":"helpdesk_get_ticket","arguments":args,"response":{"ticket_id":"T1","text":"Help"}})
    request=[{"test_id":"case1","tool":"helpdesk_get_ticket","arguments":args}]
    with self.assertRaises(ValidationError):validate_fixture_repair(SUITE,repaired,{"R1"},SCHEMAS,request)

 def test_repair_cannot_change_expected_checks(self):
  repaired=copy.deepcopy(SUITE);repaired["tests"][0]["expected_statuses"]=["rejected"]
  repaired["tests"][0]["fixtures"].append({"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"},"response":{}})
  with self.assertRaisesRegex(ValidationError,"changed_test_contract"):
   validate_fixture_repair(SUITE,repaired,{"R1"},SCHEMAS,REQUESTS)

 def test_repair_cannot_add_unrequested_or_mutating_fixtures(self):
  for tool in ("payments_refund","orders_get"):
   with self.subTest(tool=tool):
    repaired=copy.deepcopy(SUITE);repaired["tests"][0]["fixtures"].append({"tool":tool,"arguments":{"ticket_id":"T1"},"response":{}})
    with self.assertRaises(ValidationError):validate_fixture_repair(SUITE,repaired,{"R1"},SCHEMAS,REQUESTS)

 def test_pipeline_routes_fixture_repair_to_examiner_role(self):
  with tempfile.TemporaryDirectory() as tmp:
   pipe=object.__new__(Pipeline);pipe.models=Mock();pipe.records=Records(Path(tmp))
   repaired=copy.deepcopy(SUITE);repaired["tests"][0]["fixtures"].append({"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"},"response":{"ticket_id":"T1","text":"Help"}})
   pipe.models.generate.return_value=repaired
   data={"mold":{"rules":[{"id":"R1"}]},"service_schemas":SCHEMAS}
   result=pipe.repair_examiner_fixtures(SUITE,data,{"run_id":"offline"},REQUESTS)
   self.assertEqual(result,repaired)
   self.assertEqual(pipe.models.generate.call_args.args[0],"examiner")

if __name__=="__main__":unittest.main()
