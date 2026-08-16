# test_gecko.py
from selenium import webdriver
from selenium.webdriver.firefox.options import Options

def test_gecko():
    options = Options()
    options.add_argument("-headless")
    try:
        # Should find geckodriver in PATH
        driver = webdriver.Firefox(options=options)
        driver.get("https://example.com")
        print(f"✅ geckodriver working! Page title: {driver.title}")
        driver.quit()
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    test_gecko()
