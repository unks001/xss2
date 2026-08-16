import requests

url = "http://localhost:3000"
params = {"form_input": "<script>alert(1)</script>"}
response = requests.get(url, params=params)
print(response.text)

