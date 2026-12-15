import unittest,tempfile,threading,queue
from pathlib import Path
from unittest.mock import patch
from requests import ConnectionError
from harness.relay import Relay
from harness.store import Store
class ReplyTests(unittest.TestCase):
 def make(self,failures):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  r=Relay.__new__(Relay);r.store=Store(Path(tmp.name)/'s.sqlite');r.lock=threading.RLock();r.active={'m1'};r.reply_clients=queue.Queue();r.logs=[];r.dispatches=[]
  r.log=lambda kind,data:r.logs.append((kind,data))
  def dispatch(*args):r.dispatches.append(args);return {'status':'handled','summary':'original'}
  r.dispatch=dispatch
  class Client:
   def __init__(self):self.calls=[];self.failures=failures
   def call(self,name,args):
    self.calls.append((name,args))
    if self.failures:self.failures-=1;raise ConnectionError('synthetic lost reply')
    return {'structuredContent':{'status':'accepted'}}
  c=Client();r.reply_clients.put(c);return r,c
 @patch('harness.relay.time.sleep')
 def test_retry_keeps_successful_output(self,_):
  r,c=self.make(1);item={'message_id':'m1','kind':'health','tool':'describe','args':{}}
  r.handle(item)
  self.assertEqual(len(c.calls),2);self.assertEqual(c.calls[0],c.calls[1]);self.assertNotIn('error',c.calls[1][1]);self.assertEqual(len(r.dispatches),1)
 @patch('harness.relay.time.sleep')
 def test_unconfirmed_result_is_replayed_without_reexecution(self,_):
  r,c=self.make(3);item={'message_id':'m1','kind':'health','tool':'describe','args':{}}
  r.handle(item);self.assertEqual(len(c.calls),3);r.handle(item)
  self.assertEqual(len(r.dispatches),1);self.assertEqual(len(c.calls),4);self.assertTrue(all('error' not in a for _,a in c.calls))
if __name__=='__main__':unittest.main()
