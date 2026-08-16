from flask import Flask, make_response, set_cookie

app = Flask(__name__)

@app.route('/login')
def login():
    resp = make_response("Logged in!")
    
    # VULNERABLE cookie (default)
    # resp.set_cookie('sessionId', 'abc123xyz')
    
    # SECURE cookie with flags
    resp.set_cookie(
        'sessionId', 
        'abc123xyz',
        httponly=True,      # Can't be read by JavaScript
        samesite='Strict',  # Only sent for same-site requests
        secure=True         # Only sent over HTTPS (production)
    )
    return resp
