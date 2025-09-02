import time
import json
import os
import signal
import sys
import random
import traceback
import socket
import subprocess
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import WebDriverException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager
import database
from database import Database

WEBSITES = [
    "https://cse.buet.ac.bd/moodle/",
    "https://google.com",
    "https://prothomalo.com",
]

TRACES_PER_SITE = 900 #Sart with 10 for testing, change to 1000 for full dataset
FINGERPRINTING_URL = "http://localhost:5000" 
OUTPUT_PATH = "dataset.json"

# Initialize the database to save trace data reliably
database.db = Database(WEBSITES)

""" Signal handler to ensure data is saved before quitting. """
def signal_handler(sig, frame):
    print("\nReceived termination signal. Exiting gracefully...")
    try:
        database.db.export_to_json(OUTPUT_PATH)
    except:
        pass
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

"""
Helper functions
"""

def is_server_running(host='127.0.0.1', port=5000):
    """Check if the Flask server is running."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex((host, port))
    sock.close()
    return result == 0

def start_flask_server():
    """Start the Flask server if it's not running."""
    if not is_server_running():
        print("Flask server not running. Starting server...")
        try:
            subprocess.Popen([sys.executable, "app.py"], 
                           stdout=subprocess.DEVNULL, 
                           stderr=subprocess.DEVNULL)
            for i in range(10):
                time.sleep(1)
                if is_server_running():
                    print("Flask server started successfully!")
                    return True
            print("Failed to start Flask server")
            return False
        except Exception as e:
            print(f"Error starting Flask server: {e}")
            return False
    else:
        print("Flask server is already running")
        return True

def setup_webdriver():
    """Set up the Selenium WebDriver with Chrome options for maximum stability."""
    chrome_options = Options()
    
    # Basic window settings
    chrome_options.add_argument("--window-size=1280,720")
    
    # Stability and performance options
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-extensions")
    chrome_options.add_argument("--disable-plugins")
    chrome_options.add_argument("--disable-web-security")
    chrome_options.add_argument("--disable-features=VizDisplayCompositor")
    chrome_options.add_argument("--disable-background-timer-throttling")
    chrome_options.add_argument("--disable-backgrounding-occluded-windows")
    chrome_options.add_argument("--disable-renderer-backgrounding")
    chrome_options.add_argument("--disable-background-networking")
    chrome_options.add_argument("--disable-ipc-flooding-protection")
    chrome_options.add_argument("--memory-pressure-off")
    chrome_options.add_argument("--max_old_space_size=4096")
    
    # Remove automation indicators
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # Set page load strategy
    chrome_options.page_load_strategy = 'normal'
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        # Set timeouts
        driver.set_page_load_timeout(30)
        driver.implicitly_wait(10)
        
        # Remove webdriver property
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        return driver
    except Exception as e:
        print(f"Error setting up WebDriver: {e}")
        raise

def retrieve_traces_from_backend(driver):
    """Retrieve traces from the backend API."""
    try:
        traces = driver.execute_script("""
            return fetch('/api/get_results')
                .then(response => response.ok ? response.json() : {traces: []})
                .then(data => data.traces || [])
                .catch(() => []);
        """)
        
        count = len(traces) if traces else 0
        print(f"  - Retrieved {count} traces from backend API" if count else "  - No traces found in backend storage")
        return traces or []
    except Exception as e:
        print(f"  - Error retrieving traces: {e}")
        return []

def clear_trace_results(driver, wait):
    """Clear all results from the backend by pressing the button."""
    try:
        clear_button = wait.until(EC.element_to_be_clickable(
            (By.XPATH, "//button[contains(text(), 'Clear all results')]")
        ))
        clear_button.click()

        wait.until(EC.text_to_be_present_in_element(
            (By.XPATH, "//div[@role='alert']"), "Cleared"))
        print("  - Cleared backend storage")
        time.sleep(1)
    except TimeoutException:
        print("  - Warning: Could not find or click clear button")

def is_collection_complete():
    """Check if target number of traces have been collected."""
    try:
        current_counts = database.db.get_traces_collected()
        remaining_counts = {website: max(0, TRACES_PER_SITE - count) 
                          for website, count in current_counts.items()}
        return sum(remaining_counts.values()) == 0
    except Exception as e:
        print(f"Error checking collection status: {e}")
        return False

def simulate_user_activity(driver, duration=8):
    """Simulate realistic user activity on the target website."""
    try:
        print(f"    - Simulating user activity for {duration} seconds...")
        end_time = time.time() + duration
        
        while time.time() < end_time:
            scroll_actions = [
                "window.scrollBy(0, 300);",
                "window.scrollBy(0, -200);",
                "window.scrollTo(0, document.body.scrollHeight/2);",
                "window.scrollTo(0, 0);",
            ]
            
            action = random.choice(scroll_actions)
            driver.execute_script(action)
            time.sleep(random.uniform(0.5, 1.5))
            
        print("    - User activity simulation completed")
        
    except Exception as e:
        print(f"    - Error during user activity simulation: {e}")

def collect_single_trace(driver, wait, website_url):
    """Collect a single trace for the specified website."""
    try:
        print(f"  - Collecting trace for: {website_url}")
        
        # Step 1: Ensure we're on the fingerprinting website
        if driver.current_url != FINGERPRINTING_URL:
            driver.get(FINGERPRINTING_URL)
            time.sleep(2)
        
        fingerprinting_tab = driver.current_window_handle
        
        # Step 2: Click the "Collect trace" button
        collect_button = wait.until(EC.element_to_be_clickable(
            (By.XPATH, "//button[contains(text(), 'Collect trace')]")
        ))
        collect_button.click()
        print("    - Started trace collection")
        
        time.sleep(1)
        
        # Step 3: Open target website in new tab
        driver.execute_script("window.open('');")
        target_tab = driver.window_handles[-1]
        driver.switch_to.window(target_tab)
        
        try:
            driver.get(website_url)
            print(f"    - Opened target website: {website_url}")
            time.sleep(3)
            simulate_user_activity(driver, duration=8)
        except Exception as e:
            print(f"    - Error loading target website: {e}")
        
        # Step 4: Close target tab and return to fingerprinting tab
        try:
            if len(driver.window_handles) > 1:
                driver.close()
            
            driver.switch_to.window(fingerprinting_tab)
            print("    - Returned to fingerprinting tab")
        except Exception as e:
            print(f"    - Error managing browser tabs: {e}")
            # Try to recover
            try:
                available_windows = driver.window_handles
                if available_windows:
                    driver.switch_to.window(available_windows[0])
                    if driver.current_url != FINGERPRINTING_URL:
                        driver.get(FINGERPRINTING_URL)
                        time.sleep(2)
                else:
                    driver.get(FINGERPRINTING_URL)
                    time.sleep(2)
            except Exception as recovery_error:
                print(f"    - Error during recovery: {recovery_error}")
                return False
        
        # Step 5: Wait for trace collection to complete
        try:
            wait.until(EC.text_to_be_present_in_element(
                (By.XPATH, "//div[@role='alert']"), "complete"))
            print("    - Trace collection completed successfully")
            time.sleep(1)
            return True
        except TimeoutException:
            print("    - Warning: Trace collection may not have completed properly")
            return False
            
    except Exception as e:
        print(f"    - Error during trace collection: {e}")
        return False

def collect_fingerprints(driver, target_counts=None):
    """Main logic to collect fingerprints."""
    try:
        wait = WebDriverWait(driver, 15)
        new_traces_collected = 0
        
        # Step 1: Calculate remaining traces needed
        current_counts = database.db.get_traces_collected()
        
        if target_counts is None:
            target_counts = {website: TRACES_PER_SITE for website in WEBSITES}
        
        remaining_counts = {website: max(0, target_counts[website] - current_counts.get(website, 0)) 
                          for website in WEBSITES}
        
        print(f"Target traces per site: {TRACES_PER_SITE}")
        print("Current progress:")
        for website in WEBSITES:
            current = current_counts.get(website, 0)
            remaining = remaining_counts[website]
            print(f"  - {website}: {current}/{target_counts[website]} (need {remaining} more)")
        
        total_remaining = sum(remaining_counts.values())
        if total_remaining == 0:
            print("All target traces have been collected!")
            return 0
        
        # Step 2: Navigate to fingerprinting website
        try:
            driver.get(FINGERPRINTING_URL)
            time.sleep(3)
        except Exception as e:
            print(f"Error navigating to fingerprinting website: {e}")
            return 0
        
        # Clear any existing traces to start fresh
        try:
            clear_trace_results(driver, wait)
        except Exception as e:
            print(f"Warning: Could not clear results: {e}")
        
        # Step 3: Collect traces for each website
        for website_url in WEBSITES:
            needed = remaining_counts[website_url]
            if needed <= 0:
                print(f"Skipping {website_url} - target already reached")
                continue
                
            print(f"\nCollecting {needed} traces for {website_url}:")
            
            for trace_num in range(needed):
                print(f"  Trace {trace_num + 1}/{needed}")
                
                success = collect_single_trace(driver, wait, website_url)
                
                if success:
                    # Step 4: Retrieve and save traces
                    traces = retrieve_traces_from_backend(driver)
                    
                    if traces:
                        # Save the most recent trace using database
                        latest_trace = traces[-1]
                        website_index = WEBSITES.index(website_url)
                        trace_data = latest_trace.get('trace_data', [])
                        
                        if database.db.save_trace(website_url, website_index, trace_data):
                            new_traces_collected += 1
                            print(f"    - Saved trace to database")
                        
                        # Clear backend to avoid memory issues
                        try:
                            clear_trace_results(driver, wait)
                        except Exception as e:
                            print(f"    - Warning: Could not clear results: {e}")
                    else:
                        print(f"    - Warning: No trace data retrieved")
                else:
                    print(f"    - Failed to collect trace")
                
                # Brief pause between traces
                time.sleep(2)
        
        print(f"\nCollection session complete. New traces collected: {new_traces_collected}")
        return new_traces_collected
        
    except Exception as e:
        print(f"Error in collect_fingerprints: {e}")
        return 0

def main():
    """Main function to start the collection process."""
    driver = None
    
    try:
        print("=== Website Fingerprint Collection Started ===")
        
        # Step 1: Check and start Flask server
        if not start_flask_server():
            print("Failed to start Flask server. Exiting.")
            return
        
        # Step 2: Initialize database
        database.db.init_database()
        print("Database initialized")
        
        # Step 3: Set up WebDriver
        print("Setting up Chrome WebDriver...")
        driver = setup_webdriver()
        print("WebDriver setup complete")
        
        # Step 4: Main collection loop
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries and not is_collection_complete():
            print(f"\n--- Collection Attempt {retry_count + 1}/{max_retries} ---")
            
            try:
                new_traces = collect_fingerprints(driver)
                
                if new_traces > 0:
                    print(f"Progress: Collected {new_traces} new traces this session")
                    retry_count = 0  # Reset retry count on successful collection
                else:
                    retry_count += 1
                    print("No new traces collected. Retrying...")
                    
            except Exception as e:
                print(f"Error during collection: {e}")
                retry_count += 1
                
                # Restart driver if it crashed
                if driver:
                    try:
                        driver.quit()
                    except:
                        pass
                
                if retry_count < max_retries:
                    print("Restarting WebDriver...")
                    driver = setup_webdriver()
                    time.sleep(5)
        
        # Step 5: Export data and show final statistics
        database.db.export_to_json(OUTPUT_PATH)
        
        final_counts = database.db.get_traces_collected()
        print(f"\nFINAL RESULTS:")
        print(f"Trace counts: {final_counts}")
        total_collected = sum(final_counts.values())
        target_total = len(WEBSITES) * TRACES_PER_SITE
        print(f"Total collected: {total_collected}/{target_total}")
        
        if is_collection_complete():
            print("\n🎉 Collection target achieved!")
        else:
            print(f"\n⚠️  Collection incomplete after {max_retries} attempts")
            
    except KeyboardInterrupt:
        print("\nCollection interrupted by user")
    except Exception as e:
        print(f"Fatal error: {e}")
        traceback.print_exc()
    finally:
        if driver:
            try:
                driver.quit()
                print("WebDriver closed successfully")
            except:
                pass

if __name__ == "__main__":
    main()