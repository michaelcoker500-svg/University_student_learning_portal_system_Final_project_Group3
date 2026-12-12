"""Optional mobile verification page. Keep the QR secret out of request URLs."""

import os
from urllib.parse import urlsplit
from .portal_data import PortalError


def origin():
    url = os.getenv("USLP_PHONE_ORIGIN", "").strip().rstrip("/")
    if url:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise PortalError("Configure USLP_PHONE_ORIGIN with an HTTPS origin.", 503)
    return url


def serve(handler):
    body = b"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>USLP attendance</title>
    <style>body{font:18px system-ui;background:#f1f5fa;color:#17365d;margin:8vh auto;padding:20px;max-width:420px}
    input,button{display:block;width:100%;box-sizing:border-box;padding:12px;margin:8px 0 20px;font:inherit;border-radius:8px;border:1px solid #abc}
    button{color:white;background:#17365d}output{font-weight:bold;overflow-wrap:anywhere}</style>
    <main><small>GROUP THREE / USLP</small><h1>Verify attendance</h1>
    <form id="verify" method="post"><label>Student username<input id="account" autocomplete="username" required></label>
    <label>Password<input id="secret" type="password" autocomplete="current-password" required></label>
    <button>Get my attendance code</button></form><output aria-live="polite"></output></main>
    <script>
    const qr=location.hash.slice(1),form=document.querySelector('form'),out=document.querySelector('output');
    history.replaceState(null,'',location.pathname);
    if(!qr){form.hidden=true;out.textContent='Scan the current class QR code.'}
    form.onsubmit=async e=>{e.preventDefault(); const btn=form.querySelector('button');btn.disabled=true;
    out.textContent='Checking enrolment...';
    try{let response=await fetch('/attendance/verify',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({username:document.querySelector('#account').value,password:document.querySelector('#secret').value,token:qr})});
    let r=await response.json();if(response.ok){form.hidden=true;
    out.textContent='Enter '+r.code+' in desktop QR attendance before '+new Date(r.expires_at).toLocaleTimeString()+'. You are only marked after desktop confirmation.'}
    else out.textContent=r.error}catch{out.textContent='Connection failed. Try scanning again.'}
    finally{document.querySelector('#secret').value='';btn.disabled=false}}
    </script></html>"""
    handler.send_response(200)
    for key, value in [
        ("Content-Type", "text/html; charset=utf-8"),
        ("Cache-Control", "no-store"),
        ("Referrer-Policy", "no-referrer"),
        (
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
        ),
        ("Content-Length", str(len(body))),
    ]:
        handler.send_header(key, value)
    handler.end_headers()
    handler.wfile.write(body)
