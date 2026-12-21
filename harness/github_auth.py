"""Dedicated publishing identity; no use of ambient Git credential managers."""
import os,re,sys
from pathlib import Path

def load_github_credentials(path,expected_owner=None):
    if not path:raise ValueError("Dedicated GitHub credential file is required")
    try:lines=Path(path).read_text(encoding="utf-8-sig").splitlines()
    except OSError:raise ValueError("Dedicated GitHub credential file is unavailable") from None
    fields={}
    for line in lines:
        key,separator,value=line.partition("=")
        if separator and key.strip() in {"GITHUB_TOKEN","GITHUB_OWNER"}:
            fields[key.strip()]=value.strip().strip('"').strip("'")
    owner=fields.get("GITHUB_OWNER","");token=fields.get("GITHUB_TOKEN","")
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?",owner):raise ValueError("Invalid dedicated GitHub owner")
    if not token or any(c.isspace() for c in token):raise ValueError("Dedicated GitHub token is missing or malformed")
    if expected_owner and owner.lower()!=expected_owner.lower():raise ValueError("Dedicated GitHub owner does not match configuration")
    return {"owner":owner,"token":token}

def credential_helper_main():
    # Git calls this only through a per-command helper; never store a token.
    if len(sys.argv)!=2 or sys.argv[1]!="get":return 0
    request={}
    for line in sys.stdin:
        line=line.rstrip("\r\n")
        if not line:break
        key,separator,value=line.partition("=")
        if separator:request[key]=value
    expected=os.environ.get("TRP2_GITHUB_OWNER","")
    if not expected or request.get("protocol")!="https" or request.get("host")!="github.com":return 1
    path=request.get("path","")
    pattern=re.escape(expected)+r"/trp2-product-[A-Za-z0-9_-]{1,80}(?:\.git)?"
    if not re.fullmatch(pattern,path,re.IGNORECASE):return 1
    try:credentials=load_github_credentials(os.environ.get("TRP2_GITHUB_CREDENTIAL_FILE"),expected)
    except ValueError:return 1
    # stdout is Git's private credential pipe, never an application log.
    sys.stdout.write("username=x-access-token\npassword="+credentials["token"]+"\n\n")
    return 0

if __name__=="__main__":sys.exit(credential_helper_main())
