import requests
from bs4 import BeautifulSoup
import time
import math

# Store ID to name mapping
STORES = {
    "145": "Flushing, NY",
    "115": "Brooklyn, NY",
    "105": "Yonkers, NY",
    "171": "Westbury, NY",
    "075": "North Jersey, NJ",
}


def scrape_micro_products(location, delay=1.0, computer_parts_only=True, progress_callback=None):
    """
    Scrape Microcenter open box products for a given store location.
    
    Args:
        location: Store ID (e.g., "145" for Flushing)
        delay: Seconds to wait between page requests
        computer_parts_only: If True, only scrape computer parts. If False, scrape all categories.
        progress_callback: Optional function(current_page, total_pages) for progress updates
    
    Returns a dict: {product_name: {original_price, sale_price, link, store}}
    """
    session = requests.Session()
    products = {}
    
    # Set store cookie
    session.get(f"https://www.microcenter.com/?storeID={location}")
    
    # Build URL based on category filter
    if computer_parts_only:
        base_url = 'https://www.microcenter.com/search/search_results.aspx?fq=Valuable+Links:Open+Box,category:Computer+Parts|94'
    else:
        base_url = 'https://www.microcenter.com/search/search_results.aspx?fq=Valuable+Links:Open+Box&myStore=true'
    
    response = session.get(f"{base_url}&page=1")
    soup = BeautifulSoup(response.text, 'html.parser')

    total_items = int(str(soup.find('a', class_='dimValLink active').text).split()[0])
    pages = math.ceil(total_items / 24)
    
    store_name = STORES.get(location, location)

    for page in range(1, pages + 1):
        if progress_callback:
            progress_callback(page, pages)
        
        time.sleep(delay)
        url = f"{base_url}&page={page}"
        response = session.get(url)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        for product in soup.find_all('li', class_='product_wrapper'):
            try:
                product_name = str(product.find('div', class_='result_left').find('a')['data-name'])
                original_price = float(str(product.find('div', class_='result_left').find('a')['data-price']))
                sale_price = float(str(product.find('div', class_='result_right').find('strong').text).replace('$', '').replace(',', ''))
                link = "https://www.microcenter.com" + product.find('div', class_='result_right').find('div', class_='h2').find('a')['href']
            except:
                continue
            
            products[product_name] = {
                'original_price': original_price,
                'sale_price': sale_price,
                'link': link,
                'store': store_name,
            }

    return products