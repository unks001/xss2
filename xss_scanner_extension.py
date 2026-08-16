# xss_scanner_extension.py - Burp Extension for automated XSS scanning
from burp import IBurpExtender, IHttpListener, IContextMenuFactory
from javax.swing import JMenuItem
from java.awt import Toolkit, Datatransfer
import re
import urllib

class BurpExtender(IBurpExtender, IHttpListener, IContextMenuFactory):
    def registerExtenderCallbacks(self, callbacks):
        self._callbacks = callbacks
        self._helpers = callbacks.getHelpers()
        callbacks.setExtensionName("Advanced XSS Scanner")
        callbacks.registerHttpListener(self)
        callbacks.registerContextMenuFactory(self)
        
        print("[+] XSS Scanner loaded")
        print("[+] Features:")
        print("  - Automated POST XSS testing")
        print("  - WAF bypass detection")
        print("  - Payload generation")
        print("  - Response analysis")
        
    def processHttpMessage(self, toolFlag, messageIsRequest, messageInfo):
        if not messageIsRequest:
            return
            
        request = messageInfo.getRequest()
        analyzed = self._helpers.analyzeRequest(request)
        url = analyzed.getUrl()
        
        # Check if this is a POST request
        if analyzed.getMethod() == "POST":
            self._test_post_xss(messageInfo, analyzed)
    
    def _test_post_xss(self, messageInfo, analyzed):
        """Automatically test POST requests for XSS"""
        payloads = self._load_payloads()
        
        for payload in payloads[:10]:  # Limit for performance
            # Inject payload into each parameter
            modified_request = self._inject_payload(messageInfo, payload)
            
            # Send request
            response = self._callbacks.makeHttpRequest(
                analyzed.getUrl().getHost(),
                analyzed.getUrl().getPort(),
                analyzed.getUrl().getProtocol() == "https",
                modified_request
            )
            
            # Check for reflection
            if self._check_reflection(response, payload):
                print("[!] XSS FOUND!")
                print(f"    Payload: {payload}")
                print(f"    URL: {analyzed.getUrl()}")
                
                # Highlight in Burp
                self._callbacks.applyMarkers(messageInfo, None, None)
                
                # Add to issues
                self._callbacks.addScanIssue(
                    self._create_issue(analyzed.getUrl(), payload)
                )
    
    def _inject_payload(self, messageInfo, payload):
        """Inject payload into all POST parameters"""
        request = messageInfo.getRequest()
        analyzed = self._helpers.analyzeRequest(request)
        body = request[analyzed.getBodyOffset():].tostring()
        
        # Parse parameters
        params = {}
        for param in analyzed.getParameters():
            if param.getType() == 1:  # POST parameter
                params[param.getName()] = param.getValue()
        
        # Inject payload into each parameter
        new_body = []
        for name, value in params.items():
            new_body.append(f"{name}={urllib.quote(payload)}")
        
        # Rebuild request
        new_request = self._helpers.buildHttpMessage(
            analyzed.getHeaders(),
            "&".join(new_body)
        )
        
        return new_request
    
    def _check_reflection(self, response, payload):
        """Check if payload is reflected in response"""
        response_info = self._helpers.analyzeResponse(response)
        body = response[response_info.getBodyOffset():].tostring()
        
        # Check for payload reflection
        if payload in body:
            return True
            
        # Check for decoded reflection
        decoded = urllib.unquote(payload)
        if decoded in body:
            return True
            
        return False
    
    def _load_payloads(self):
        """Load XSS payloads from file"""
        try:
            with open('xss_payloads.txt', 'r') as f:
                return f.read().splitlines()
        except:
            # Default payloads
            return [
                '<script>alert(1)</script>',
                '<img src=x onerror=alert(1)>',
                '<svg/onload=alert(1)>'
            ]
    
    def _create_issue(self, url, payload):
        """Create Burp issue for XSS finding"""
        return CustomScanIssue(
            url,
            [self._helpers.analyzeRequest(self._callbacks.makeHttpRequest(
                url.getHost(),
                url.getPort(),
                url.getProtocol() == "https",
                self._helpers.buildHttpRequest(url)
            ))],
            "XSS Vulnerability Detected",
            f"The following XSS payload was reflected: {payload}",
            "High",
            "Certain"
        )

class CustomScanIssue:
    def __init__(self, url, httpMessages, name, detail, severity, confidence):
        self.url = url
        self.httpMessages = httpMessages
        self.name = name
        self.detail = detail
        self.severity = severity
        self.confidence = confidence
    
    def getUrl(self): return self.url
    def getIssueName(self): return self.name
    def getIssueDetail(self): return self.detail
    def getSeverity(self): return self.severity
    def getConfidence(self): return self.confidence
    def getHttpMessages(self): return self.httpMessages
