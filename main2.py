import requests
from bs4 import BeautifulSoup
import random
from selenium import webdriver
from webdriver_manager.firefox import GeckoDriverManager
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
import pandas as pd
import time
from job import Job

JOB_TARGET = "data scientist"

def GET_UA():
    uastrings = [
        "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.111 Safari/537.36",
        "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/28.0.1500.72 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_10) AppleWebKit/600.1.25 (KHTML, like Gecko) Version/8.0 Safari/600.1.25",
        "Mozilla/5.0 (Windows NT 6.1; WOW64; rv:33.0) Gecko/20100101 Firefox/33.0",
        "Mozilla/5.0 (Windows NT 6.3; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.111 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_10_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.111 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_9_5) AppleWebKit/600.1.17 (KHTML, like Gecko) Version/7.1 Safari/537.85.10",
        "Mozilla/5.0 (Windows NT 6.1; WOW64; Trident/7.0; rv:11.0) like Gecko",
        "Mozilla/5.0 (Windows NT 6.3; WOW64; rv:33.0) Gecko/20100101 Firefox/33.0",
        "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/38.0.2125.104 Safari/537.36"
        ]

    return random.choice(uastrings)

"""
    from pywebcopy import save_webpage
    from pywebcopy import save_website
    
    #url = 'http://www.indeed.com/jobs?q=data+scientist&start=' + str(1)
    url = 'http://it.indeed.com/'
    download_folder = './'
    
    #kwargs = {'bypass_robots': True, 'project_name': 'recognisable-name'}
    
    save_website(url=url, project_name="recognisable-name", bypass_robots=True,
          debug=True,
          open_in_browser=True,
          delay=True,
          threaded=True)
    #save_webpage(url, download_folder, **kwargs)
    
    
    exit()
"""

search_string = "Indeed.com"
search_string = search_string.replace(' ', '+')

driver = webdriver.Firefox(service=Service(GeckoDriverManager().install()))
headers = {'User-Agent': GET_UA()}
#url = "http://www.google.it"
#response = requests.get(url, headers=headers)
#driver.get(url)

matched_elements = driver.get("https://www.google.com/search?q=" + search_string + "&start=" + str(1))
time.sleep(1)
#get the window handle after the window has opened

results = driver.find_elements(By.CLASS_NAME, 'MjjYud')  # finds webresults
for element in results:
    div = element.find_elements(By.XPATH, './/*')
    for d in div:
        print(d.text)

target = div[0]
target.click() # clicks the first one
############################RIFIUTA COOKIE##################################
driver.implicitly_wait(10)
results = driver.find_elements(By.ID, 'onetrust-reject-all-handler')  # finds webresults
for r in results:
    print(r.text)
###########################################################################
results[0].click()


#results = driver.find_elements(By.CLASS_NAME, 'yosegi-EmbeddedLabelInput yosegi-InlineWhatWhere-what')  # finds webresults
#print(results)
#exit()
#############################SEARCH############################################
name_job = driver.find_elements(By.ID,"text-input-what")
#driver.execute_script("arguments[0].setAttribute('value','data scientist')", name_job)
name_job[0].click()
for i in range(40):
    name_job[0].send_keys(Keys.BACK_SPACE)
name_job[0].send_keys(JOB_TARGET)
#name_job[0].send_keys(Keys.RETURN)

driver.implicitly_wait(random.randint(1, 10))
where_job = driver.find_elements(By.ID,"text-input-where")
where_job[0].click()
for i in range(40):
    where_job[0].send_keys(Keys.BACK_SPACE)
where_job[0].send_keys("Italy")
#where_job[0].send_keys(Keys.RETURN)

driver.implicitly_wait(random.randint(1, 10))
search_button = driver.find_element(By.CLASS_NAME, "yosegi-InlineWhatWhere-primaryButton")
search_button.click()

##################################END SEARCH################################


##################################CLOSE GOOGLE POP UP#######################
############################################################################

rv = ""
current_page = 2
i = 0
try:
    while(1):
        driver.implicitly_wait(10)
        job_squares = driver.find_elements(By.CLASS_NAME,"job_seen_beacon")
        for el in job_squares:
            print(el.text)
            rv+= "\n"
            rv+= el.text
            rv+= "\n\n"
            i = i + 1

        btn = driver.find_element(By.XPATH, "//a[@data-testid='pagination-page-" + current_page.__str__() + "']")
        print("//a[@data-testid='pagination-page-" + current_page.__str__() + "']")
        current_page = current_page + 1
        btn.click()
except Exception as e:
    print(rv)
    print("last_page ", current_page.__str__())
    print(e)

print(i)

exit()
###########################################################################
for i in range(0, 1000, 1000):
    headers = {'User-Agent': GET_UA()}
    url = 'http://www.indeed.com/jobs?q=blockchain+scientist&start=' + str(i)
    response = requests.get(url, headers=headers)
    driver.get(url)
    print(driver.title)
    content = response.content
    soup = BeautifulSoup(content, "html.parser")
    print(soup)