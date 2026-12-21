"""Dedicated GitHub identity tests. API writes and network pushes are mocked."""
import io,json,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from harness.github_auth import load_github_credentials,credential_helper_main
from harness.factory_repos import Repositories,git

class GitHubPublishingTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.secret=self.root/"outside-credentials.env";self.secret.write_text("GITHUB_OWNER=example-publisher\nGITHUB_TOKEN=synthetic-token-not-real\n")
  self.config={"github":{"enabled":True,"owner":"example-publisher","private":False,"credentials_file":str(self.secret)},"publish_required":True}
  self.repos=Repositories(self.root,self.config)
  self.network=patch("socket.socket.connect",side_effect=AssertionError("No network"));self.network.start();self.addCleanup(self.network.stop)
 def response(self,code,data):
  r=Mock(status_code=code);r.json.return_value=data;return r
 def test_dedicated_file_owner_and_token(self):
  value=load_github_credentials(self.secret,"EXAMPLE-PUBLISHER");self.assertEqual(value["owner"],"example-publisher")
 def test_owner_mismatch_rejected(self):
  with self.assertRaisesRegex(ValueError,"does not match"):load_github_credentials(self.secret,"old-account")
 def test_missing_token_rejected(self):
  self.secret.write_text("GITHUB_OWNER=example-publisher\n")
  with self.assertRaisesRegex(ValueError,"token"):load_github_credentials(self.secret,"example-publisher")
 def test_api_uses_dedicated_token_without_git_credential_lookup(self):
  session=Mock();session.get.return_value=self.response(200,{"login":"example-publisher","id":123})
  with patch("harness.factory_repos.requests.Session",return_value=session),patch("harness.factory_repos.subprocess.run") as run:
   self.repos.github()
  run.assert_not_called();self.assertEqual(session.headers.update.call_args.args[0]["Authorization"],"Bearer synthetic-token-not-real")
  self.assertFalse(session.get.call_args.kwargs["allow_redirects"])
 def test_api_identity_mismatch_rejected(self):
  session=Mock();session.get.return_value=self.response(200,{"login":"old-account"})
  with patch("harness.factory_repos.requests.Session",return_value=session):
   with self.assertRaisesRegex(ValueError,"identity"):self.repos.github()
 def test_api_auth_failure_does_not_cache_session(self):
  session=Mock();session.get.return_value=self.response(401,{})
  with patch("harness.factory_repos.requests.Session",return_value=session):
   with self.assertRaises(ValueError):self.repos.github()
  self.assertIsNone(self.repos.session)
 def helper(self,request,operation="get"):
  output=io.StringIO()
  with patch.dict(os.environ,{"TRP2_GITHUB_CREDENTIAL_FILE":str(self.secret),"TRP2_GITHUB_OWNER":"example-publisher"}),patch("sys.argv",["helper",operation]),patch("sys.stdin",io.StringIO(request)),patch("sys.stdout",output):code=credential_helper_main()
  return code,output.getvalue()
 def test_helper_only_answers_configured_product_namespace(self):
  code,output=self.helper("protocol=https\nhost=github.com\npath=example-publisher/trp2-product-fixture.git\n\n")
  self.assertEqual(code,0);self.assertIn("password=synthetic-token-not-real",output)
 def test_helper_refuses_other_hosts_accounts_or_repositories(self):
  for host,path in (("other.example","example-publisher/trp2-product-fixture.git"),("github.com","old-account/trp2-product-fixture.git"),("github.com","example-publisher/unrelated.git")):
   code,output=self.helper("protocol=https\nhost="+host+"\npath="+path+"\n\n")
   self.assertEqual(code,1);self.assertEqual(output,"")
 def test_helper_store_and_erase_never_print_token(self):
  for operation in ("store","erase"):
   code,output=self.helper("",operation);self.assertEqual(code,0);self.assertEqual(output,"")
 def test_git_uses_scoped_helper_and_keeps_token_out_of_arguments_and_env(self):
  with patch("harness.factory_repos.subprocess.check_output",return_value="ok") as call:
   self.repos.authenticated_git(self.root,"ls-remote","https://github.com/example-publisher/trp2-product-fixture.git","refs/heads/main")
  args=call.call_args.args[0];env=call.call_args.kwargs["env"]
  self.assertIn("credential.helper=",args);self.assertIn("credential.useHttpPath=true",args)
  self.assertNotIn("synthetic-token-not-real",str(args));self.assertNotIn("synthetic-token-not-real",str(env));self.assertEqual(env["GIT_TERMINAL_PROMPT"],"0")
 def test_actual_git_helper_protocol_works_offline(self):
  with patch("harness.factory_repos.subprocess.check_output",return_value="ok") as call:self.repos.authenticated_git(self.root,"unused")
  argv=call.call_args.args[0][:-1]+["credential","fill"]
  result=subprocess.run(argv,input="protocol=https\nhost=github.com\npath=example-publisher/trp2-product-fixture.git\n\n",capture_output=True,text=True,env=call.call_args.kwargs["env"],timeout=15)
  self.assertEqual(result.returncode,0);self.assertIn("password=synthetic-token-not-real",result.stdout)
 def prepare(self):
  session=Mock();session.get.side_effect=[self.response(404,{}),self.response(200,[])]
  session.post.side_effect=[self.response(201,{"html_url":"https://github.com/example-publisher/trp2-product-fixture","private":False}),self.response(201,{"number":9})]
  self.repos.identity={"login":"example-publisher","id":123}
  with patch.object(self.repos,"github",return_value=session):value=self.repos.prepare("fixture",{"run_id":"synthetic","order_id":"order","version":"1.0.0"})
  return value,session
 def test_prepare_public_repo_issue_and_local_commit_identity(self):
  (repo,remote,issue),session=self.prepare()
  self.assertEqual(issue,9);self.assertEqual(remote,"https://github.com/example-publisher/trp2-product-fixture")
  self.assertFalse(session.post.call_args_list[0].kwargs["json"]["private"])
  self.assertEqual(git(repo,"config","user.email"),"123+example-publisher@users.noreply.github.com")
  self.assertEqual(git(repo,"remote","get-url","origin"),remote+".git")
 def test_commit_uses_verified_url_and_checks_remote_sha(self):
  (repo,remote,issue),_=self.prepare();(self.root/"runtime").mkdir()
  for name in ("sdk.py","worker.py"):(self.root/"runtime"/name).write_text("# synthetic runtime\n")
  def authenticate(repo,*args):return git(repo,"rev-parse","HEAD")+" refs/heads/main" if args[0]=="ls-remote" else ""
  with patch.object(self.repos,"authenticated_git",side_effect=authenticate) as call:
   sha=self.repos.commit(repo,remote,issue,{"run_id":"synthetic","order_id":"order","version":"1.0.0"},{"rules":[]},"# synthetic app")
  self.assertEqual(call.call_args_list[0].args[1:],("push",remote+".git","main"));self.assertEqual(sha,git(repo,"rev-parse","HEAD"))
  self.assertNotIn("synthetic-token-not-real",git(repo,"config","--list"))
 def test_visibility_mismatch_rejected_without_making_repo_public(self):
  session=Mock();session.get.return_value=self.response(200,{"html_url":"https://github.com/example-publisher/trp2-product-fixture","private":True})
  with patch.object(self.repos,"github",return_value=session):
   with self.assertRaisesRegex(ValueError,"visibility"):self.repos.prepare("fixture",{"run_id":"r","order_id":"o","version":"1.0.0"})
  session.patch.assert_not_called();session.post.assert_not_called()
 def test_wrong_remote_owner_rejected(self):
  session=Mock();session.get.return_value=self.response(200,{"html_url":"https://github.com/old-account/trp2-product-fixture","private":False})
  with patch.object(self.repos,"github",return_value=session):
   with self.assertRaisesRegex(ValueError,"unexpected"):self.repos.prepare("fixture",{"run_id":"r","order_id":"o","version":"1.0.0"})

if __name__=="__main__":unittest.main()
