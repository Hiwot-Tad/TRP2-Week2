"""Offline contract tests for NVIDIA-hosted structured output handling."""
import copy,json,socket,tempfile,unittest
import requests
from pathlib import Path
from unittest.mock import Mock,patch

from harness.factory_config import load_config
from harness.factory_models import Models,ModelError,StructuredOutputError,nvidia_structured_parameters,gemini_json_parameters,retry_after_seconds
from harness.factory_records import Records
from harness.factory_validation import ValidationError,generate_validated,validate
from harness.store import Store

SCHEMA={"type":"object","required":["ok","count"],"properties":{
 "ok":{"type":"boolean"},"count":{"type":"integer"}}}
VALUE={"ok":True,"count":3}
CONTEXT={"run_id":"offline-nvidia","order_id":"test","product_id":"p","version":"1.0.0"}

class NvidiaStructuredTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.records=Records(self.root,[]);self.store=Store(self.root/"state.sqlite3")
  self.config={"models":{"examiner":{"provider":"nvidia","id":"nvidia/nemotron-3.5-lightning-30b-a3b",
      "base_url":"https://integrate.api.nvidia.com/v1","key_env":"NVIDIA_API_KEY","free_only":True,
      "structured_output":{"mode":"json_object"}}},"max_input_characters":20000,
      "max_model_calls_per_order":10,"model_min_interval_seconds":0,"max_output_tokens":500,
      "model_timeout_seconds":1}
  self.models=Models(self.config,{"NVIDIA_API_KEY":"offline-key"},self.store,self.records)
  self.patch=patch("harness.factory_models.requests.post");self.post=self.patch.start();self.addCleanup(self.patch.stop)
  self.sleep=patch("harness.factory_models.time.sleep");self.sleep_mock=self.sleep.start();self.addCleanup(self.sleep.stop)
  self.network=patch("socket.socket.connect",side_effect=AssertionError("network prohibited"));self.network.start();self.addCleanup(self.network.stop)
 def response(self,content='{"ok":true,"count":3}',finish="stop",status=200):
  response=Mock(status_code=status,headers={})
  response.json.return_value={"choices":[{"message":{"content":content},"finish_reason":finish}],
      "usage":{"prompt_tokens":5,"completion_tokens":4,"prompt_tokens_details":{"cached_tokens":0}}}
  return response
 def test_nvidia_json_mode_payload_and_valid_json(self):
  self.post.return_value=self.response()
  self.assertEqual(self.models.generate("examiner","system","user",CONTEXT,output_schema=SCHEMA),VALUE)
  call=self.post.call_args;body=call.kwargs["json"]
  self.assertEqual(call.args[0],"https://integrate.api.nvidia.com/v1/chat/completions")
  self.assertEqual(body["response_format"],{"type":"json_object"})
  self.assertEqual(body["chat_template_kwargs"],{"enable_thinking":False})
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text(encoding="utf-8").splitlines()[0])
  self.assertEqual(row["structured_output_mode"],"json_object");self.assertEqual(row["provider_status"],200)
  self.assertNotIn("offline-key",json.dumps(row))
 def test_schema_mode_sends_the_current_operation_schema(self):
  self.config["models"]["examiner"]["structured_output"]={"mode":"json_schema","schema_name":"factory_suite"}
  self.post.return_value=self.response()
  self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
  self.assertEqual(self.post.call_args.kwargs["json"]["response_format"],{
      "type":"json_schema","json_schema":{"name":"factory_suite","strict":False,"schema":SCHEMA}})
  self.assertEqual(self.post.call_args.kwargs["timeout"],1)
 def test_schema_mode_requires_operation_schema_before_request(self):
  self.config["models"]["examiner"]["structured_output"]={"mode":"json_schema"}
  with self.assertRaisesRegex(ModelError,"requires the operation schema"):
   self.models.generate("examiner","s","u",CONTEXT)
  self.post.assert_not_called()
 def test_guided_json_is_limited_to_explicit_self_hosted_nim(self):
  model={"structured_output":{"mode":"guided_json"}}
  with self.assertRaisesRegex(ModelError,"self-hosted NIM"):
   nvidia_structured_parameters(model,SCHEMA)
  params,mode=nvidia_structured_parameters({"structured_output":{"mode":"guided_json","endpoint_kind":"self_hosted_nim"}},SCHEMA)
  self.assertEqual(mode,"guided_json");self.assertEqual(params,{"nvext":{"guided_json":SCHEMA}})
 def test_prompt_only_compatibility_sends_no_constrained_parameters(self):
  self.config["models"]["examiner"]["structured_output"]={"mode":"prompt_only"}
  self.post.return_value=self.response()
  self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
  body=self.post.call_args.kwargs["json"]
  self.assertNotIn("response_format",body);self.assertNotIn("nvext",body)
 def test_empty_response_is_rejected_and_recorded(self):
  self.post.return_value=self.response(content="")
  with self.assertRaisesRegex(StructuredOutputError,"empty_content"):
   self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text(encoding="utf-8"))
  self.assertEqual((row["provider_status"],row["error_type"]),(200,"StructuredOutputError"))
 def test_invalid_json_is_rejected(self):
  self.post.return_value=self.response(content="{bad json}")
  with self.assertRaisesRegex(StructuredOutputError,"invalid_json_object"):
   self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
 def test_markdown_json_uses_existing_compatibility_policy(self):
  self.post.return_value=self.response(content='```json\n{"ok":true,"count":3}\n```')
  self.assertEqual(self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA),VALUE)
 def test_missing_required_field_is_rejected_by_operation_validator(self):
  self.post.side_effect=[self.response(content='{"ok":true}')]*3
  with self.assertRaisesRegex(ValidationError,"correction_limit"):
   generate_validated(self.models,"examiner","s","u",CONTEXT,
       lambda value:validate(value,SCHEMA,"test"),"test",self.records,output_schema=SCHEMA)
  self.assertEqual(self.post.call_count,2)
 def test_wrong_field_type_is_rejected_by_operation_validator(self):
  self.post.side_effect=[self.response(content='{"ok":"yes","count":3}')]*3
  with self.assertRaisesRegex(ValidationError,"correction_limit"):
   generate_validated(self.models,"examiner","s","u",CONTEXT,
       lambda value:validate(value,SCHEMA,"test"),"test",self.records,output_schema=SCHEMA)
  self.assertEqual(self.post.call_count,2)
 def test_truncated_completion_is_rejected(self):
  self.post.return_value=self.response(content='{"ok":true',finish="length")
  with self.assertRaisesRegex(StructuredOutputError,"truncated_output"):
   self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
 def test_transient_provider_failure_retries_then_succeeds(self):
  self.post.side_effect=[Mock(status_code=503,headers={}),self.response()]
  self.assertEqual(self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA),VALUE)
  self.assertEqual(self.post.call_count,2)
 def test_503_retry_after_is_honored_and_receipts_record_attempts(self):
  unavailable=Mock(status_code=503,headers={"Retry-After":"5","Server":"gateway","Via":"upstream"})
  self.post.side_effect=[unavailable,self.response()]
  with patch("harness.factory_models.random.uniform",return_value=.25):
   self.assertEqual(self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA),VALUE)
  self.sleep_mock.assert_called_once_with(5.25)
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text(encoding="utf-8"))
  self.assertEqual(row["request_attempts"],2)
  self.assertEqual([item["status"] for item in row["attempt_receipts"]],[503,200])
  self.assertEqual(row["attempt_receipts"][0]["headers"],{"retry-after":"5","server":"gateway","via":"upstream"})
  self.assertGreaterEqual(row["attempt_receipts"][0]["elapsed_ms"],0)
  self.assertEqual(row["attempt_receipts"][0]["retry_in_seconds"],5.25)
 def test_retry_after_http_date_is_parsed(self):
  from datetime import datetime,timezone
  self.assertEqual(retry_after_seconds("Wed, 21 Oct 2015 07:28:10 GMT",datetime(2015,10,21,7,28,0,tzinfo=timezone.utc)),10)
  self.assertIsNone(retry_after_seconds("not-a-date"))
 def test_transient_backoff_uses_bounded_exponential_jitter(self):
  self.post.side_effect=[Mock(status_code=503,headers={}) for _ in range(2)]+[self.response()]
  with patch("harness.factory_models.random.uniform",side_effect=[1.0,2.0]):
   self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
  self.assertEqual([call.args[0] for call in self.sleep_mock.call_args_list],[1.0,2.0])
 def test_transient_provider_retry_exhaustion_is_bounded_and_recorded(self):
  self.post.side_effect=[Mock(status_code=503,headers={}) for _ in range(3)]
  with patch("harness.factory_models.random.uniform",side_effect=[1.0,2.0]):
   with self.assertRaisesRegex(ModelError,"Provider HTTP 503"):
    self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA)
  self.assertEqual(self.post.call_count,3)
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text(encoding="utf-8"))
  self.assertEqual((row["provider_status"],row["request_attempts"]),(503,3))
  self.assertEqual([item["status"] for item in row["attempt_receipts"]],[503,503,503])
  self.assertEqual([item["retry_in_seconds"] for item in row["attempt_receipts"][:2]],[1.0,2.0])
 def test_timeout_is_recorded_without_claiming_provider_status_or_usage(self):
  self.post.side_effect=requests.ReadTimeout("offline timeout")
  with self.assertRaisesRegex(ModelError,"ReadTimeout"):
   self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA,timeout_seconds=0.25,max_output_tokens=17)
  self.assertEqual(self.post.call_args.kwargs["timeout"],0.25)
  self.assertEqual(self.post.call_args.kwargs["json"]["max_tokens"],17)
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text(encoding="utf-8"))
  self.assertEqual(row["failure_category"],"timeout")
  self.assertEqual(row["request_timeout_seconds"],0.25)
  self.assertIsNone(row["provider_status"])
  self.assertEqual(row["usage"],{})
 def test_provider_capability_configuration_rejects_unknown_and_hosted_guided_json(self):
  config={"models":{"builder":{"provider":"nvidia","id":"nvidia/model","key_env":"NVIDIA_API_KEY",
      "base_url":"https://integrate.api.nvidia.com/v1","free_only":True,
      "structured_output":{"mode":"guided_json"}},"examiner":{"provider":"gemini","id":"gemini-model",
      "key_env":"GEMINI_API_KEY","base_url":"https://generativelanguage.googleapis.com/v1beta","free_only":True}},
      "test_mode_only":True}
  path=self.root/"config.json";path.write_text(json.dumps(config),encoding="utf-8")
  with self.assertRaisesRegex(ValueError,"self-hosted NIM"):load_config(path)
  config["models"]["builder"]["structured_output"]={"mode":"unknown"};path.write_text(json.dumps(config),encoding="utf-8")
  with self.assertRaisesRegex(ValueError,"Unsupported NVIDIA"):load_config(path)
 def test_gemini_request_does_not_receive_nvidia_parameters(self):
  self.config["models"]["examiner"]={"provider":"gemini","id":"gemini-model","base_url":"https://gemini.invalid/v1beta",
      "key_env":"GEMINI_API_KEY","free_only":True,"structured_output":{"mode":"json_object"}}
  self.models=Models(self.config,{"GEMINI_API_KEY":"offline-key"},self.store,self.records)
  response=Mock(status_code=200);response.json.return_value={"candidates":[{"finishReason":"STOP",
      "content":{"parts":[{"text":"{\"ok\":true,\"count\":3}"}]}}],"usageMetadata":{"promptTokenCount":2,"candidatesTokenCount":3}}
  self.post.return_value=response
  self.assertEqual(self.models.generate("examiner","s","u",CONTEXT,output_schema=SCHEMA),VALUE)
  body=self.post.call_args.kwargs["json"]
  self.assertEqual(body["generationConfig"]["responseMimeType"],"application/json")
  self.assertEqual(body["generationConfig"]["responseJsonSchema"],SCHEMA)
  self.assertNotIn("response_format",body);self.assertNotIn("nvext",body)
  row=json.loads((self.root/"ledger/factory-stages.jsonl").read_text(encoding="utf-8").splitlines()[-1])
  self.assertEqual(row["structured_output_mode"],"gemini_json_schema")
 def test_gemini_schema_forwarding_keeps_shape_and_drops_costly_host_only_bounds(self):
  schema={"type":"object","required":["choice"],"properties":{"choice":{"oneOf":[
   {"type":"string","enum":["a","b"],"pattern":"^[ab]$"},{"type":"integer","minimum":1,"maximum":4}],
   "minItems":1,"uniqueItems":True}}}
  params,mode=gemini_json_parameters(schema)
  self.assertEqual(mode,"gemini_json_schema")
  self.assertEqual(params["responseMimeType"],"application/json")
  choice=params["responseJsonSchema"]["properties"]["choice"]
  self.assertIn("anyOf",choice);self.assertNotIn("oneOf",choice)
  self.assertNotIn("pattern",choice["anyOf"][0]);self.assertIn("enum",choice["anyOf"][0])
  self.assertNotIn("uniqueItems",params["responseJsonSchema"]["properties"]["choice"])
  self.assertNotIn("minItems",params["responseJsonSchema"]["properties"]["choice"])
  self.assertNotIn("minimum",choice["anyOf"][1]);self.assertNotIn("maximum",choice["anyOf"][1])

if __name__=="__main__":unittest.main()
