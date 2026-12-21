"""Purely mocked Relay outage recovery. No real clients, connections or sleeps."""
import queue,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import requests
from harness.relay import Relay
from harness.store import Store

def http_error(status):
 response=requests.Response();response.status_code=status
 return requests.HTTPError('Synthetic unavailable response with secret-looking text',response=response)

class ReconnectTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.relay=Relay.__new__(Relay);r=self.relay;r.store=Store(Path(self.tmp.name)/'state.sqlite3')
  r.reply_clients=queue.Queue();r.lock=threading.RLock();r.active=set();r.config={'id':'offline'};r.pool=Mock();r.log=Mock()
  self.guard=patch('socket.socket.connect',side_effect=AssertionError('No network'));self.guard.start();self.addCleanup(self.guard.stop)
 def stopped_poll(self):
  client=Mock();client.call.side_effect=KeyboardInterrupt();return client
 @patch('harness.relay.time.sleep')
 def test_startup_503_retries_and_runs(self,sleep):
  r=self.relay;poll=self.stopped_poll();r.client=Mock(side_effect=[http_error(503),http_error(503),poll,*[Mock() for _ in range(6)]])
  r.run();self.assertEqual([c.args[0] for c in sleep.call_args_list],[1,2]);self.assertEqual(r.reply_clients.qsize(),6)
  errors=[c.args[1] for c in r.log.call_args_list if c.args[0]=='connection_retry']
  self.assertEqual([e['http_status'] for e in errors],[503,503])
 @patch('harness.relay.time.sleep')
 def test_reply_pool_initialization_recovers(self,sleep):
  r=self.relay;r.client=Mock(side_effect=[self.stopped_poll(),http_error(503),*[Mock() for _ in range(6)]])
  r.run();sleep.assert_called_once_with(1);self.assertEqual(r.reply_clients.qsize(),6)
 @patch('harness.relay.time.sleep')
 def test_poll_and_reconnect_failures_recover_before_next_message(self,sleep):
  r=self.relay;old=Mock();old.call.side_effect=http_error(503)
  item={'message_id':'synthetic','kind':'health','tool':'describe','args':{}}
  new=Mock();new.call.side_effect=[{'item':item},{'acked':True},KeyboardInterrupt()]
  r.client=Mock(side_effect=[old,*[Mock() for _ in range(6)],http_error(503),requests.Timeout(),new])
  r.run();r.pool.submit.assert_called_once_with(r.handle,item)
  retry=[c for c in r.log.call_args_list if c.args[0]=='connection_retry'];self.assertEqual(len(retry),2)
 @patch('harness.relay.time.sleep')
 def test_backoff_is_capped(self,sleep):
  r=self.relay;healthy=Mock();r.client=Mock(side_effect=[http_error(503) for _ in range(7)]+[healthy])
  self.assertIs(r.connect_with_retry('mock'),healthy)
  self.assertEqual([c.args[0] for c in sleep.call_args_list],[1,2,4,8,10,10,10])
 @patch('harness.relay.time.sleep')
 def test_authentication_errors_are_not_retried(self,sleep):
  for status in (401,403):
   r=self.relay;r.client=Mock(side_effect=http_error(status))
   with self.assertRaises(requests.HTTPError):r.connect_with_retry('mock')
   self.assertEqual(r.client.call_count,1)
  sleep.assert_not_called()
 @patch('harness.relay.time.sleep')
 def test_network_timeout_retries(self,sleep):
  r=self.relay;healthy=Mock();r.client=Mock(side_effect=[requests.Timeout(),healthy])
  self.assertIs(r.connect_with_retry('mock'),healthy);sleep.assert_called_once_with(1)
 @patch('harness.relay.time.sleep')
 def test_ctrl_c_stops_during_startup_reconnect(self,sleep):
  r=self.relay;r.client=Mock(side_effect=[http_error(503),KeyboardInterrupt()]);r.run()
  self.assertEqual(r.reply_clients.qsize(),0)
 @patch('harness.relay.time.sleep')
 def test_error_logs_exclude_raw_exception_and_credentials(self,sleep):
  r=self.relay;secret='SYNTHETIC_PRIVATE_VALUE';response=requests.Response();response.status_code=503
  r.client=Mock(side_effect=[requests.HTTPError(secret,response=response),Mock()]);r.connect_with_retry('mock')
  self.assertNotIn(secret,str(r.log.call_args_list));self.assertEqual(r.log.call_args.args[1]['http_status'],503)


 @patch('harness.relay.time.sleep')
 def test_reduced_startup_reply_connections(self,sleep):
  r=self.relay;r.reply_client_count=2;r.client=Mock(side_effect=[self.stopped_poll(),Mock(),Mock()])
  r.run();self.assertEqual(r.client.call_count,3);self.assertEqual(r.reply_clients.qsize(),2)
 def test_ssl_diagnostics_do_not_expose_raw_error(self):
  exc=requests.exceptions.SSLError('https://private.example?token=SYNTHETIC_SECRET CERTIFICATE_VERIFY_FAILED')
  info=self.relay.connection_error(exc)
  self.assertEqual(info['tls_reason'],'CERTIFICATE_VERIFY_FAILED');self.assertNotIn('SYNTHETIC_SECRET',str(info))
 def test_connection_status_is_visible_without_raw_credentials(self):
  output=__import__('io').StringIO()
  with patch('harness.relay.ROOT',Path(self.tmp.name)),patch('sys.stdout',output):
   Relay.log(self.relay,'starting',{})
   Relay.log(self.relay,'connected',{'agent_id':'synthetic'})
   Relay.log(self.relay,'connection_retry',{'error_type':'SSLError','tls_reason':'CERTIFICATE_VERIFY_FAILED','retry_in_seconds':2})
  self.assertIn('Relay ready:',output.getvalue());self.assertIn('CERTIFICATE_VERIFY_FAILED',output.getvalue())


 def test_missing_response_id_is_classified(self):
  info=self.relay.connection_error(RuntimeError('MCP response ID missing'))
  self.assertEqual(info['mcp_reason'],'response_id_missing')
 def test_rpc_error_code_logged_without_raw_message(self):
  info=self.relay.connection_error(RuntimeError('{"code":-32602,"message":"SYNTHETIC_PRIVATE_VALUE"}'))
  self.assertEqual(info['rpc_code'],-32602);self.assertNotIn('SYNTHETIC_PRIVATE_VALUE',str(info))
 def test_tool_error_known_code_is_classified(self):
  info=self.relay.connection_error(RuntimeError('{"isError":true,"structuredContent":{"error":{"code":"rate_limited","secret":"SYNTHETIC_PRIVATE_VALUE"}}}'))
  self.assertEqual(info['mcp_reason'],'rate_limited');self.assertNotIn('SYNTHETIC_PRIVATE_VALUE',str(info))
 def test_unknown_runtime_message_is_not_exposed(self):
  info=self.relay.connection_error(RuntimeError('SYNTHETIC_PRIVATE_VALUE'))
  self.assertEqual(info['mcp_reason'],'runtime_error');self.assertNotIn('SYNTHETIC_PRIVATE_VALUE',str(info))

if __name__=='__main__':unittest.main()
