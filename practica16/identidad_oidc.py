"""Display non-secret OIDC identity claims without logging the token."""
import base64
import json
import os
from urllib.request import Request, urlopen

url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]+"&audience=sts.amazonaws.com"
request=Request(url,headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
with urlopen(request,timeout=20) as response:
    token=json.load(response)["value"]
payload=token.split(".")[1]
claims=json.loads(base64.urlsafe_b64decode(payload+"="*(-len(payload)%4)))
print(json.dumps({key:claims.get(key) for key in ("iss","aud","sub","repository","ref")}))
