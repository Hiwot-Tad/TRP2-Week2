import unittest,tempfile,threading,queue
from pathlib import Path
from unittest.mock import Mock,patch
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
  r,c=self.make(4);item={'message_id':'m1','kind':'health','tool':'describe','args':{}}
  r.handle(item);self.assertEqual(len(c.calls),4)
  self.assertEqual(r.store.get('relay_reply_outbox','m1')['status'],'pending')
  r.handle(item)
  self.assertEqual(len(r.dispatches),1);self.assertEqual(len(c.calls),5);self.assertEqual(r.store.get('relay_reply_outbox','m1')['status'],'accepted')
  self.assertTrue(all('error' not in a for _,a in c.calls))
 def test_expired_reply_is_terminal_and_does_not_repeat_dispatch(self):
  r,c=self.make(0);item={'message_id':'m1','kind':'health','tool':'describe','args':{},'deadline_ms':1}
  r.store.put('relay_reply_outbox','m1',{'body':{'output':{'status':'handled','summary':'original'}},'deadline_epoch':1,'attempts':0,'status':'pending'})
  self.assertFalse(r.send_reply(c,'m1',output={'status':'handled','summary':'original'},item=item))
  self.assertEqual(r.store.get('relay_reply_outbox','m1')['status'],'expired')
  self.assertEqual(c.calls,[])
 def test_duplicate_accepted_message_resends_cached_reply_without_dispatch(self):
  r,c=self.make(0);output={'status':'handled','summary':'original'}
  r.store.put('messages','m1',output)
  r.store.put('relay_reply_outbox','m1',{'body':{'output':output},'deadline_epoch':None,'attempts':1,'status':'accepted'})
  r.handle({'message_id':'m1','kind':'health','tool':'describe','args':{}})
  self.assertEqual(len(c.calls),1);self.assertEqual(c.calls[0][1],{'message_id':'m1','output':output})
  self.assertEqual(r.dispatches,[])
 def test_pending_reply_survives_restart_without_business_reexecution(self):
  r,c=self.make(0)
  r.active.clear()
  r.store.put('relay_reply_outbox','m1',{'body':{'output':{'status':'handled','summary':'original'}},'deadline_epoch':None,'attempts':4,'status':'pending'})
  r.retry_saved_reply('m1')
  self.assertEqual(r.store.get('relay_reply_outbox','m1')['status'],'accepted')
  self.assertEqual(len(c.calls),1);self.assertEqual(r.dispatches,[])

 def replay_boundary(self,cached):
  r,c=self.make(0);r.pool=Mock();r.config={'id':'offline-only'}
  if cached is not None:r.store.put('messages','m1',cached)
  class PollClient:
   polls=0
   def call(self,name,args):
    if name=='endpoint_inbox_next':
     self.polls+=1
     if self.polls>1:raise KeyboardInterrupt()
     return {'item':{'message_id':'m1','kind':'health','tool':'describe','args':{}}}
    if name=='endpoint_inbox_ack':return {'acked':True}
    raise AssertionError('Unexpected mock transport operation')
  client=PollClient();r.client=Mock(return_value=client)
  r.run();return r,c
 def test_active_completed_retry_schedules_cached_reply(self):
  saved={'status':'handled','summary':'original'};r,c=self.replay_boundary(saved)
  r.pool.submit.assert_called_once()
  callback=r.pool.submit.call_args.args[0];item=r.pool.submit.call_args.args[1]
  callback(item)
  self.assertEqual(r.dispatches,[]);self.assertEqual(c.calls[-1][1]['output'],saved)
 def test_active_empty_cached_result_is_also_replied(self):
  r,c=self.replay_boundary({});r.pool.submit.assert_called_once()
  r.pool.submit.call_args.args[0](r.pool.submit.call_args.args[1])
  self.assertEqual(c.calls[-1][1]['output'],{});self.assertEqual(r.dispatches,[])
 def test_active_unfinished_retry_does_not_repeat_business_work(self):
  r,_=self.replay_boundary(None);r.pool.submit.assert_not_called();self.assertEqual(r.dispatches,[])


 def test_disabled_startup_resume_preserves_historical_order(self):
  r,_=self.make(0);r.resume_unfinished_orders=False;r.pool=Mock();r.config={'id':'offline-only'}
  old={'run_id':'historical-run','state':'discovering','args':{'order_id':'old-order'}}
  r.store.put('orders','historical-run:old-order',old)
  class Client:
   def call(self,*args):raise KeyboardInterrupt()
  r.client=Mock(return_value=Client());r.run()
  r.pool.submit.assert_not_called();self.assertEqual(r.store.get('orders','historical-run:old-order'),old)

if __name__=='__main__':unittest.main()
