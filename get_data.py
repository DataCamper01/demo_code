import streamlit as st
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import InvalidSessionIdException
from webdriver_manager.core.os_manager import ChromeType
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException, NoAlertPresentException
from selenium.webdriver.support.ui import Select
import time
import pandas as pd
import os

DOWNLOAD_DIR = "/tmp"

@st.cache_resource
def create_driver():
    options = Options()
    options.add_argument("--headless")  # 最新 headless 模式
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")  # 避免 /dev/shm 空間不足
    options.add_argument("--single-process")  # 減少多進程問題

    prefs = {
        "download.default_directory": DOWNLOAD_DIR,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    }
    options.add_experimental_option("prefs", prefs)

    service = Service(
        ChromeDriverManager(chrome_type=ChromeType.CHROMIUM).install()
    )
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def get_driver():
    if 'driver' not in st.session_state:
        st.session_state.driver = create_driver()
    return st.session_state.driver

def safe_driver_get(url):
    driver = get_driver()
    try:
        driver.get(url)
    except InvalidSessionIdException:
        # driver失效，重新建立
        driver.quit()
        st.session_state.driver = create_driver()
        driver = st.session_state.driver
        driver.get(url)
    return driver

def find_element_with_iframe(driver, xpath):
    try:
        return driver.find_element(By.XPATH, xpath)
    except NoSuchElementException:
        pass

    iframes = driver.find_elements(By.TAG_NAME, "iframe")
    for iframe in iframes:
        driver.switch_to.frame(iframe)
        try:
            element = driver.find_element(By.XPATH, xpath)
            return element
        except NoSuchElementException:
            driver.switch_to.default_content()
            continue
        driver.switch_to.default_content()
    raise NoSuchElementException(f"Element not found: {xpath}")

def click_radio_in_iframes(driver, xpath):
    try:
        radio_btn = driver.find_element(By.XPATH, xpath)
        radio_btn.click()
        return
    except NoSuchElementException:
        pass

    iframes = driver.find_elements(By.TAG_NAME, "iframe")
    for iframe in iframes:
        driver.switch_to.frame(iframe)
        try:
            radio_btn = driver.find_element(By.XPATH, xpath)
            radio_btn.click()
            driver.switch_to.default_content()
            return
        except NoSuchElementException:
            driver.switch_to.default_content()
            continue
    raise NoSuchElementException(f"Radio button not found: {xpath}")

def login_page(driver, uuid, user_id, pwd):
    st.info("正在開啟登入頁面")
    driver.get("https://necomb.bot.com.tw/BOT_CIB_B2C_WEB/common/login/Login_1.faces")
    time.sleep(1)

    st.info("正在輸入登入資訊...")
    driver.find_element(By.ID, "form1:UUID").send_keys(uuid)
    driver.find_element(By.ID, "form1:UserID").send_keys(user_id)
    driver.find_element(By.ID, "form1:Password").send_keys(pwd)
    time.sleep(1)

    captcha_img = driver.find_element(By.CSS_SELECTOR, "#captcha img")
    captcha_path = os.path.join(DOWNLOAD_DIR, "captcha.png")
    captcha_img.screenshot(captcha_path)

    return captcha_path  # 回傳驗證碼圖片路徑給前端顯示

def safe_login_page(uuid, user_id, pwd):
    driver = get_driver()  # 取得或建立driver
    try:
        captcha_path = login_page(driver, uuid, user_id, pwd)
    except InvalidSessionIdException:
        driver.quit()
        st.session_state.driver = create_driver()
        driver = st.session_state.driver
        captcha_path = login_page(driver, uuid, user_id, pwd)
    return captcha_path

def login_submit_captcha(driver, captcha_code):
    st.info("正在輸入驗證碼並嘗試登入...")
    driver.find_element(By.ID, "form1:captchaAnswer").send_keys(captcha_code)
    driver.find_element(By.ID, "form1:loginbtn").click()
    time.sleep(2)

def download_file(driver):
    st.info("登入成功，開始執行下載流程...")
    # 點「下次再變更」
    btns = driver.find_elements(By.CLASS_NAME, "btn1")
    for btn in btns:
        if btn.text.strip() == "下次再變更":
            btn.click()
            break
    time.sleep(1)

    # 依序點擊選單
    find_element_with_iframe(driver, '//*[@id="B2C::FAO"]').click()
    time.sleep(1)
    find_element_with_iframe(driver, '//*[@id="menuSub"]/dl[2]/dt[1]/span[1]/a').click()
    time.sleep(1)
    find_element_with_iframe(driver, '//*[@id="B2C::FAO01003"]').click()
    time.sleep(1)

    # 選帳戶，篩選 option
    select_element = find_element_with_iframe(driver, '//*[@id="form1:account"]')
    select = Select(select_element)
    for option in select.options:
        if "01-7" in option.text:
            select.select_by_visible_text(option.text)
            break
    time.sleep(1)

    click_radio_in_iframes(driver, '//*[@id="form1:queryType3"]')
    time.sleep(1)
    find_element_with_iframe(driver, '//*[@id="form1:download"]').click()
    time.sleep(1)

    select_format_element = find_element_with_iframe(driver, '//*[@id="form1:formatType"]')
    select_format = Select(select_format_element)
    select_format.select_by_visible_text("Excel檔(新/UTF-8)")
    time.sleep(1)

    find_element_with_iframe(driver, '//*[@id="form1:linkCommand"]').click()
    time.sleep(1)

    try:
        alert = driver.switch_to.alert
        alert.accept()
    except NoAlertPresentException:
        pass

    # 等待檔案出現
    filename = None
    for _ in range(15):
        files = os.listdir(DOWNLOAD_DIR)
        csv_files = [f for f in files if f.endswith(".csv") and f.startswith("P")]
        if csv_files:
            filename = csv_files[0]
            break
        time.sleep(1)

    if filename is None:
        st.error("下載失敗，找不到檔案")
        return None

    filepath = os.path.join(DOWNLOAD_DIR, filename)
    st.success(f"檔案下載完成：{filepath}")
    return filepath

def process_file(file_path):
    df = pd.read_csv(file_path)

    def process_note(note):
        note = note.strip(" '")
        if note.startswith('金資代收'):
            tail = note.replace('金資代收', '')
            tail = tail[2:]
            if tail:
                last_char = tail[-1]
                if last_char in '012345A':
                    return '金資代收 {}'.format(last_char)
                elif last_char in '6789':
                    return '金資代收6-9'
        return note

    df['備註(調整)'] = df['備註'].str.strip(" '").apply(process_note)
    df_sub = df.groupby('備註(調整)').agg(總交易金額=('交易金額', 'sum')).reset_index().sort_values(by='備註(調整)')
    total = sum(df_sub['總交易金額'])
    df_sub = pd.concat([df_sub, pd.DataFrame([{'備註(調整)': '總計', '總交易金額': total}])], ignore_index=True)

    df1 = df.drop(columns=['備註(調整)'])
    df2 = df.drop(columns=['備註(調整)']).sort_values(by = "備註")

    # 將結果寫入 BytesIO，回傳給前端下載按鈕
    from io import BytesIO
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df1.to_excel(writer, sheet_name='原表', index=False)
        df2.to_excel(writer, sheet_name='排序表', index=False)
        df_sub.to_excel(writer, sheet_name='彙總表', index=False)
    output.seek(0)
    return output

# Streamlit 前端邏輯


if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    password = st.text_input("請輸入密碼", type="password")
    if st.button("登入"):
        if password == st.secrets["login_password"]:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("密碼錯誤，請重試")
    st.stop()

st.title("BOT 銀行交易明細下載系統")

if "driver" not in st.session_state:
    st.session_state.driver = None

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "captcha_path" not in st.session_state:
    st.session_state.captcha_path = None

with st.form("login_form", clear_on_submit=False):
    uuid = st.secrets["uuid"]
    user_id = st.secrets["user_id"]
    pwd = st.secrets["pwd"]
    submitted = st.form_submit_button("取得驗證碼")


if submitted:
    if not all([uuid, user_id, pwd]):
        st.warning("請填寫所有登入欄位")
    else:
        if st.session_state.driver is None:
            st.session_state.driver = create_driver()

        captcha_path = safe_login_page(uuid, user_id, pwd)
        st.session_state.captcha_path = captcha_path
        st.session_state.uuid = uuid
        st.session_state.user_id = user_id
        st.session_state.pwd = pwd
        st.rerun()

if st.session_state.captcha_path and not st.session_state.logged_in:
    st.image(st.session_state.captcha_path, caption="請輸入驗證碼")
    captcha_input = st.text_input("驗證碼", max_chars=6)
    if st.button("確認驗證碼"):
        login_submit_captcha(st.session_state.driver, captcha_input)
        st.session_state.logged_in = True
        st.rerun()

if st.session_state.logged_in:
    st.success("登入成功！")

    if st.button("開始下載檔案"):
        file_path = download_file(st.session_state.driver)
        if file_path:
            st.session_state.file_path = file_path
            st.success("下載完成，準備處理檔案")
            st.rerun()

if "file_path" in st.session_state:
    st.info(f"處理檔案中：{st.session_state.file_path}")
    processed_excel = process_file(st.session_state.file_path)

    st.download_button(
        label="下載處理後Excel檔案",
        data=processed_excel,
        file_name="P0007_out.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )