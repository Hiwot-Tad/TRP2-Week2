import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import requests
from harness.store import Store
from harness.world import World,WORLD_CALL_TIMEOUT_SECONDS

class WorldRetryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.store=Store(Path(self.tmp.name)/"state.sqlite3")
  self.world=World({"mcp_url":"https://offline.invalid/mcp","factory_token":"factory","app_token":"app"},"run-offline",self.store)
  self.client=Mock();self.world.client=lambda:self.client
  self.audit=patch.object(World,"audit");self.audit.start();self.addCleanup(self.audit.stop)

 def test_world_mcp_client_defaults_to_thirty_second_timeout(self):
  from harness.world import World
  with patch("harness.world.MCP") as mcp:
   world=World({"mcp_url":"https://offline.invalid/mcp","factory_token":"f","app_token":"a"},"r",self.store)
   world.client()
   self.assertEqual(mcp.call_args.kwargs["timeout"],30)

 def test_transient_timeout_connection_and_503_use_2_4_8_backoff(self):
  error503=requests.HTTPError("503")
  error503.response=Mock(status_code=503)
  self.client.call.side_effect=[requests.Timeout("slow"),requests.ConnectionError("reset"),error503,{"pages":[]}]
  with patch("harness.world.time.sleep") as sleep:
   self.assertEqual(self.world.call("policy_list",{}),{"pages":[]})
  self.assertEqual([c.args[0] for c in sleep.call_args_list],[2,4,8])
  self.assertEqual(self.client.call.call_count,4)

 def test_nontransient_http_error_is_not_retried(self):
  error=requests.HTTPError("403")
  error.response=Mock(status_code=403)
  self.client.call.side_effect=error
  with patch("harness.world.time.sleep") as sleep:
   with self.assertRaises(requests.HTTPError):self.world.call("policy_list",{})
  sleep.assert_not_called();self.assertEqual(self.client.call.call_count,1)

if __name__=="__main__":unittest.main()
