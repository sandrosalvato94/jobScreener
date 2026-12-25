import requests
from bs4 import BeautifulSoup
import cloudscraper
import random
from selenium import webdriver
import pandas as pd
from selenium.webdriver.chrome.options import Options
from selenium import webdriver
from webdriver_manager.chrome import ChromeDriverManager
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By

from webdriver_manager.firefox import GeckoDriverManager
from selenium.webdriver.firefox.service import Service

import pandas as pd

import time

HEADERS ={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:66.0) Gecko/20100101 Firefox/66.0", "Accept-Encoding":"gzip, deflate", "Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "DNT":"1","Connection":"close", "Upgrade-Insecure-Requests":"1"}

if 0:
    for job in driver.find_element(By.CLASS_NAME, 'job_seen_beacon'):

        soup = BeautifulSoup(job.get_attribute('innerHTML'), 'html.parser')
        print(soup)


        try:
            title = soup.find("a", class_="jobtitle").text.replace("\n", "").strip()

        except:
            title = 'None'

        try:
            location = soup.find(class_="location").text
        except:
            location = 'None'

        try:
            company = soup.find(class_="company").text.replace("\n", "").strip()
        except:
            company = 'None'

        try:
            salary = soup.find(class_="salary").text.replace("\n", "").strip()
        except:
            salary = 'None'

        try:
            sponsored = soup.find(class_="sponsoredGray").text
            sponsored = "Sponsored"
        except:
            sponsored = "Organic"

        sum_div = job.find_element_by_class_name('summary')

        try:
            sum_div.click()
        except:
            close_button = driver.find('popover-x-button-close')[0]
            close_button.click()
            sum_div.click()
        driver.implicitly_wait(2)


        df = df.append({'Title': title, 'Location': location, "Company": company, "Salary": salary,
                        "Sponsored": sponsored, "Description": job_desc}, ignore_index=True)

    exit()

if 0:
    from selenium import webdriver
    import pandas as pd
    from bs4 import BeautifulSoup

    from selenium.webdriver.chrome.options import Options
    from selenium import webdriver
    from webdriver_manager.chrome import ChromeDriverManager
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    import time

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))
    print(driver)

    df = pd.DataFrame(columns=["Title", "Location", "Company", "Salary", "Sponsored", "Description"])

    for i in range(0, 50, 10):
        driver.get('http://www.glassdoor.com/')

        jobs = []
        driver.implicitly_wait(20)
        wait = WebDriverWait(driver, 10)



        #elem = driver.find_element(By.XPATH, '//*')
        #source_code = elem.get_attribute("outerHTML")
        #source_code.encode('utf-8')
        #print(source_code)

        if 1:
            for job in driver.find_element(By.CLASS_NAME, 'job_seen_beacon'):

                soup = BeautifulSoup(job.get_attribute('innerHTML'), 'html.parser')
                print(soup)

            if 0:
                try:
                    title = soup.find("a", class_="jobtitle").text.replace("\n", "").strip()

                except:
                    title = 'None'

                try:
                    location = soup.find(class_="location").text
                except:
                    location = 'None'

                try:
                    company = soup.find(class_="company").text.replace("\n", "").strip()
                except:
                    company = 'None'

                try:
                    salary = soup.find(class_="salary").text.replace("\n", "").strip()
                except:
                    salary = 'None'

                try:
                    sponsored = soup.find(class_="sponsoredGray").text
                    sponsored = "Sponsored"
                except:
                    sponsored = "Organic"

                sum_div = job.find_element_by_class_name('summary')

                try:
                    sum_div.click()
                except:
                    close_button = driver.find('popover-x-button-close')[0]
                    close_button.click()
                    sum_div.click()
                driver.implicitly_wait(2)
                try:
                    job_desc = driver.find_element_by_css_selector('div#vjs-desc').text
                    print(job_desc)
                except:
                    job_desc = 'None'

                df = df.append({'Title': title, 'Location': location, "Company": company, "Salary": salary,
                                "Sponsored": sponsored, "Description": job_desc}, ignore_index=True)

    #df.to_csv("test.csv", index=False)
else:

    def GET_UA():
        uastrings = [
            "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.111 Safari/537.36", \
            "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/28.0.1500.72 Safari/537.36", \
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_10) AppleWebKit/600.1.25 (KHTML, like Gecko) Version/8.0 Safari/600.1.25", \
            "Mozilla/5.0 (Windows NT 6.1; WOW64; rv:33.0) Gecko/20100101 Firefox/33.0", \
            "Mozilla/5.0 (Windows NT 6.3; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.111 Safari/537.36", \
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_10_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.111 Safari/537.36", \
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_9_5) AppleWebKit/600.1.17 (KHTML, like Gecko) Version/7.1 Safari/537.85.10", \
            "Mozilla/5.0 (Windows NT 6.1; WOW64; Trident/7.0; rv:11.0) like Gecko", \
            "Mozilla/5.0 (Windows NT 6.3; WOW64; rv:33.0) Gecko/20100101 Firefox/33.0", \
            "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.104 Safari/537.36" \
            ]

        return random.choice(uastrings)

    texts = []

    #scraper = cloudscraper.create_scraper(delay=10,   browser={'custom': 'ScraperBot/1.0',})

    """
        scraper = cloudscraper.create_scraper(browser={'browser': 'chrome','platform': 'windows','mobile': False})
        html = scraper.get("http://www.indeed.com/jobs?q=data+scientist&start=0").content
        soup = BeautifulSoup(html, 'html.parser')
        print(soup)
    """

    options = Options()
    driver = webdriver.Firefox(service=Service(GeckoDriverManager().install()))

    for i in range(0,1000,1000): # cycle through 100 pages of indeed job resources

        headers = {'User-Agent': GET_UA()}
        url = 'http://www.indeed.com/jobs?q=data+scientist&start='+str(i)
        content = None
        #req = scraper.get('http://www.indeed.com/jobs?q=data+scientist&start='+str(i))
        #print(req)
        #soup = BeautifulSoup(req.text, "html.parser")
        #texts += [a.text for a in soup.findAll('span', {'class':'summary'})]
        try:
            response = requests.get(url, headers=headers)
            ct = response.headers['Content-Type'].lower().strip()
            if 'text/html' in ct:
                content = response.content
                soup = BeautifulSoup(content, "html.parser")
            else:
                content = response.content
                soup = None

        except Exception as e:
            print("Error:", str(e))
            break

        print(soup)

    print(texts)
