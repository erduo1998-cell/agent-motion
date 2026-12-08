"""Network boundary of the H3 image-reference adapter."""
from decimal import Decimal, InvalidOperation
import http.client
import ipaddress
import json
import os
import socket
import ssl
from urllib.parse import quote, urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

BASE = 'https://api.lk888.ai'
MAX_VIDEO = 512 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class SubmissionNotSent(ValueError):
    """The paid HTTP request could not have reached the service."""


class SubmissionConnection(http.client.HTTPSConnection):
    def connect(self):
        # DNS, TCP, a proxy CONNECT and TLS all finish before http.client sends
        # our POST headers or body. A subsequent write/read error is ambiguous.
        try:
            super().connect()
        except (OSError, http.client.HTTPException):
            raise SubmissionNotSent('Connection setup failed before the H3 submission was sent.') from None


class SubmissionHTTPSHandler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(SubmissionConnection, request, context=self._context)


def amount(value):
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        raise ValueError('Missing or invalid price.') from None
    if not result.is_finite() or result < 0:
        raise ValueError('Invalid price.')
    return result


def api(method, path, body=None):
    key = os.environ.get('AGENT_MOTION_H3_KEY')
    if not key or not key.isascii() or any(c.isspace() or not c.isprintable() for c in key):
        error = SubmissionNotSent if method == 'POST' else ValueError
        raise error('Set a valid AGENT_MOTION_H3_KEY in your local environment.')
    request = Request(BASE + path, data=body, method=method, headers={
        'Authorization': 'Bearer '+key, 'Accept': 'application/json', 'Content-Type': 'application/json'})
    handlers = [NoRedirect()]
    if method == 'POST':
        handlers.append(SubmissionHTTPSHandler())
    try:
        with build_opener(*handlers).open(request, timeout=90) as stream:
            raw = stream.read(5*1024*1024+1)
    except (OSError, http.client.HTTPException) as error:
        if isinstance(error, HTTPError):
            error.close()
        raise ValueError(f'H3 {method} did not finish (HTTP {getattr(error,"code","unavailable")}).') from None
    if len(raw) > 5*1024*1024:
        raise ValueError('H3 response is too large.')
    result=json.loads(raw)
    if not isinstance(result,dict):
        raise ValueError('Unexpected H3 response.')
    return result


def estimate(payload):
    """Read the current key's route before using that key for a submission."""
    key = api('GET','/v1/skills/key')
    pricing = api('GET','/v1/skills/models/minimax-h3/pricing')
    routes=[r for r in pricing.get('channel_groups',[]) if r.get('group_name')=='DMC-default' and
            r.get('is_active') is True and r.get('in_key_whitelist') is True and r.get('excluded_for_this_key') is False]
    if not (pricing.get('available_for_this_key') is True and len(routes)==1 and key.get('status')==1
            and key.get('custom_groups_in_effect') is True):
        raise ValueError('Your key needs one active DMC-default route for H3.')
    route=routes[0]
    groups=key.get('custom_groups',[])
    if len(groups)!=1 or groups[0].get('model')!='minimax-h3' or groups[0].get('group_ids')!=[route['group_id']] or groups[0].get('force_group_ids',[]) not in ([],[route['group_id']]):
        raise ValueError('Select a key restricted to the quoted DMC route.')
    rates=[r for r in route.get('option_prices',[]) if r.get('param_name')=='resolution' and r.get('option_value')=='768P']
    if len(rates)!=1 or route.get('billing_method')!='按秒' or any(amount(route.get(k,0)) for k in ('input_token_price','output_token_price','with_video_output_token_price')):
        raise ValueError('Current billing rules are not covered by this adapter.')
    free=amount(route.get('input_image_free_count'))
    rate=amount(rates[0].get('final_price'))
    if free!=int(free) or rate<=0:
        raise ValueError('Unusable live price.')
    return rate*payload['duration'] + max(0,len(payload['content'])-1-int(free))*amount(route.get('input_image_price'))


def task(result):
    item=result.get('task')
    if not isinstance(item,dict):
        data=result.get('data',result)
        item=data.get('task',data) if isinstance(data,dict) else result
    return item if isinstance(item,dict) else {}


def remote_id(result):
    item=task(result)
    for value in (item.get('id'),item.get('task_id'),result.get('task_id'),result.get('id')):
        if type(value) in (int,str) and str(value).strip():
            return str(value)
    return None


def status(job):
    reply=api('GET','/v2/query/video_generation/'+quote(job,safe=''))
    if remote_id(reply) not in (None,job):
        raise ValueError('Status refers to a different task.')
    return task(reply)


def download(url,destination):
    """Stream directly from the provider's public HTTPS media server without API credentials."""
    for _ in range(6):
        parsed=urlsplit(url)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None,443):
            raise ValueError('Expected a public HTTPS media URL.')
        addresses=socket.getaddrinfo(parsed.hostname,443,type=socket.SOCK_STREAM)
        if not addresses or not all(ipaddress.ip_address(addr[4][0]).is_global for addr in addresses):
            raise ValueError('Media URL must resolve to a public host.')
        conn=http.client.HTTPSConnection(parsed.hostname,timeout=60)
        try:
            raw=socket.create_connection((addresses[0][4][0],443),timeout=60)
            try:
                conn.sock=ssl.create_default_context().wrap_socket(raw,server_hostname=parsed.hostname)
            finally:
                raw.close()
            path=parsed.path or '/'
            conn.request('GET',path+('?' + parsed.query if parsed.query else ''),headers={'Accept':'video/*'})
            response=conn.getresponse()
            if response.status in (301,302,303,307,308):
                location=response.getheader('Location')
                if not location:
                    raise ValueError('Media redirect is missing its location.')
                url=urljoin(url,location)
                continue
            if response.status!=200:
                raise ValueError(f'Media download returned HTTP {response.status}.')
            declared=response.getheader('Content-Length')
            if declared is not None and not 0<int(declared)<=MAX_VIDEO:
                raise ValueError('Invalid media length.')
            size=0
            with destination.open('wb') as output:
                while block:=response.read(1024*1024):
                    size+=len(block)
                    if size>MAX_VIDEO:
                        raise ValueError('Media file exceeds 512 MiB.')
                    output.write(block)
            if not size or declared is not None and size!=int(declared):
                raise ValueError('Incomplete media transfer.')
            return
        finally:
            conn.close()
    raise ValueError('Too many media redirects.')
