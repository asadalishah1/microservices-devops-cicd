"""Browser tests for the main user workflows, across all three services."""
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


def place_order(driver, product, quantity):
    Select(driver.find_element(By.ID, "product")).select_by_visible_text(product)
    box = driver.find_element(By.ID, "quantity")
    box.clear()
    box.send_keys(str(quantity))
    driver.find_element(By.ID, "order-button").click()


def wait_for(driver, element_id):
    return WebDriverWait(driver, 10).until(EC.visibility_of_element_located((By.ID, element_id)))


def test_home_page_lists_products(driver, base_url):
    driver.get(base_url)
    assert driver.title == "Barakah Store"
    assert len(driver.find_elements(By.CSS_SELECTOR, "#products tr.product")) == 5


def test_order_updates_stock_and_history(driver, base_url):
    driver.get(base_url)
    before = int(driver.find_element(By.ID, "stock-3").text)
    place_order(driver, "Tasbih", 2)
    assert "total Rs 900" in wait_for(driver, "message").text
    assert int(driver.find_element(By.ID, "stock-3").text) == before - 2
    newest = driver.find_element(By.CSS_SELECTOR, "#orders tr.order")
    assert "Tasbih" in newest.text and "900" in newest.text


def test_zero_quantity_is_rejected(driver, base_url):
    driver.get(base_url)
    place_order(driver, "Miswak Pack", 0)
    assert "quantity from 1 to 100" in wait_for(driver, "error").text


def test_too_large_quantity_is_rejected_without_changing_stock(driver, base_url):
    driver.get(base_url)
    before = driver.find_element(By.ID, "stock-1").text
    place_order(driver, "Prayer Mat", 101)
    assert "quantity from 1 to 100" in wait_for(driver, "error").text
    assert driver.find_element(By.ID, "stock-1").text == before
