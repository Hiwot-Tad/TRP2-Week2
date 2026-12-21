"""No real keys or requests: OpenRouter selection, fallback and budget tests."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import requests
from harness.factory_models import Models,ModelError,StructuredOutputError
from harness.factory_config import load_config
from harness.factory_records import Records
from harness.store import Store

ROOT=Path(__file__).resolve().parents[1]
CONTEXT={"run_id":"offline-or","order_id":"order"}
PRIMARY="qwen/qwen3-coder-next";BACKUP="deepseek/deepseek-v3.2"

class OpenRouterTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.store=Store(self.root/"state.sqlite3");self.records=Records(self.root,["synthetic-key"])
  self.config=json.loads((ROOT/"factory.openrouter.example.json").read_text())
  self.config.update(max_input_characters=10000,max_output_tokens=1000,max_model_calls_per_order=14,model_timeout_seconds=1)
  self.config["paid_models"]={"enabled":True,"total_cap_usd":1}
  self.adapter=Models(self.config,{"OPENROUTER_API_KEY":"synthetic-key"},self.store,self.records)
  self.post=patch("harness.factory_openrouter.requests.post");self.http=self.post.start();self.addCleanup(self.post.stop)
  self.guard=patch("socket.socket.connect",side_effect=AssertionError("network prohibited"));self.guard.start();self.addCleanup(self.guard.stop)
 def response(self,model=PRIMARY,text='{"app_source":"complete source"}',cost=0.001):
  response=Mock(status_code=200)
  response.json.return_value={"model":model,"choices":[{"message":{"content":text},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":20,"cost":cost,"prompt_tokens_details":{"cached_tokens":0}}}
  return response
 def generate(self,context=None):return self.adapter.generate("builder","system","user",context or CONTEXT)
 def test_disabled_spending_prevents_all_requests(self):
  self.config["paid_models"]["enabled"]=False
  with self.assertRaisesRegex(ModelError,"disabled"):self.generate()
  self.http.assert_not_called()
 def test_primary_builder_and_json_price_filters(self):
  self.http.return_value=self.response();self.generate();body=self.http.call_args.kwargs["json"]
  self.assertEqual(body["model"],PRIMARY);self.assertEqual(body["response_format"],{"type":"json_object"})
  self.assertEqual(body["provider"]["max_price"],{"prompt":.30,"completion":1.20,"request":0})
  self.assertTrue(body["provider"]["require_parameters"])
 def test_unavailable_primary_uses_backup_and_logs_actual_model(self):
  self.http.side_effect=[Mock(status_code=503),self.response(BACKUP)]
  self.generate();self.assertEqual([c.kwargs["json"]["model"] for c in self.http.call_args_list],[PRIMARY,BACKUP])
  rows=[json.loads(x) for x in (self.root/"ledger/factory-stages.jsonl").read_text().splitlines()]
  self.assertTrue(rows[-1]["backup"]);self.assertEqual(rows[-1]["model"],BACKUP);self.assertEqual(rows[-1]["cost_usd"],.001)
  self.assertNotIn("synthetic-key",(self.root/"ledger/factory-stages.jsonl").read_text())
 def test_bad_primary_json_uses_backup(self):
  self.http.side_effect=[self.response(text='{"broken":'),self.response(BACKUP)]
  self.generate();self.assertEqual(self.http.call_count,2)
 def test_timeout_uses_backup_retaining_reservation(self):
  self.http.side_effect=[requests.Timeout(),self.response(BACKUP)]
  self.generate();budget=self.store.get("paid_model_budget","openrouter-builder")
  self.assertGreater(float(budget["committed_usd"]),float(budget["reported_usd"]))
 def test_authentication_and_payment_failures_do_not_fallback(self):
  for status in (401,402,403,400):
   with self.subTest(status=status):
    self.http.reset_mock();self.http.side_effect=None;self.http.return_value=Mock(status_code=status)
    with self.assertRaisesRegex(ModelError,"HTTP"):self.generate()
    self.assertEqual(self.http.call_count,1)
 def test_both_invalid_outputs_remain_structured_failure(self):
  self.http.side_effect=[self.response(text="bad"),self.response(BACKUP,text="bad")]
  with self.assertRaises(StructuredOutputError):self.generate()
  self.assertEqual(self.http.call_count,2)
 def test_shared_cap_blocks_before_request(self):
  self.config["paid_models"]["total_cap_usd"]=0.0001
  with self.assertRaisesRegex(ModelError,"cap"):self.generate()
  self.http.assert_not_called()
 def test_backup_cannot_bypass_remaining_budget(self):
  self.config["paid_models"]["total_cap_usd"]=0.005
  self.http.side_effect=[Mock(status_code=503),self.response(BACKUP)]
  with self.assertRaisesRegex(ModelError,"cap"):self.generate()
  self.assertEqual(self.http.call_count,1)
 def test_budget_persists_across_orders_and_adapter_instances(self):
  self.http.return_value=self.response();self.generate()
  second=Models(self.config,{"OPENROUTER_API_KEY":"synthetic-key"},Store(self.root/"state.sqlite3"),self.records)
  second.generate("builder","s","u",{**CONTEXT,"order_id":"another"})
  self.assertEqual(float(self.store.get("paid_model_budget","openrouter-builder")["reported_usd"]),.002)
 def test_unknown_cost_is_not_logged_as_zero(self):
  self.http.return_value=self.response(cost=None);self.generate()
  self.assertGreater(float(self.store.get("paid_model_budget","openrouter-builder")["committed_usd"]),0)
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text());self.assertIsNone(row["cost_usd"])
 def test_reported_cost_over_reservation_halts_future_calls(self):
  self.http.return_value=self.response(cost=.5)
  with self.assertRaisesRegex(ModelError,"reservation"):self.generate()
  self.assertTrue(self.store.get("paid_model_budget","openrouter-builder")["halted"])
  self.http.reset_mock()
  with self.assertRaisesRegex(ModelError,"halted"):self.generate()
  self.http.assert_not_called()
 def test_unapproved_returned_model_rejected(self):
  self.http.return_value=self.response("unexpected/model")
  with self.assertRaisesRegex(ModelError,"unapproved"):self.generate()
  self.assertEqual(self.http.call_count,1)
 def test_per_order_call_cap_still_applies(self):
  self.config["max_model_calls_per_order"]=1;self.http.side_effect=[Mock(status_code=503),self.response(BACKUP)]
  with self.assertRaisesRegex(ModelError,"call budget"):self.generate()
  self.assertEqual(self.http.call_count,1)
 def test_config_allows_disabled_builder_but_not_paid_examiner(self):
  path=self.root/"config.json";path.write_text(json.dumps(self.config));self.assertEqual(load_config(path)["models"]["builder"]["id"],PRIMARY)
  self.config["models"]["examiner"]["free_only"]=False;path.write_text(json.dumps(self.config))
  with self.assertRaises(ValueError):load_config(path)
 def test_backup_cannot_be_examiner(self):
  self.config["models"]["examiner"]["id"]=BACKUP
  path=self.root/"config.json";path.write_text(json.dumps(self.config))
  with self.assertRaisesRegex(ValueError,"differ"):load_config(path)
 def test_invalid_price_ceiling_rejected(self):
  self.config["models"]["builder"]["price_ceiling_per_million"]["output"]=float("nan")
  path=self.root/"config.json";path.write_text(json.dumps(self.config))
  with self.assertRaises(ValueError):load_config(path)

if __name__=="__main__":unittest.main()
