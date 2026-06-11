import os
import pandas as pd
import config

# === LOCAL TO CLOUD TRANSITION BLOCK ===
# For live production mode (USE_LOCAL_MOCKUP = False):
# 1. Ensure 'gspread' and 'google-api-python-client' are installed (present in requirements.txt).
# 2. Place your service account or OAuth client credentials file at the project root as 'credentials.json'.
# 3. Enable the Google Sheets API and Google Drive API in your GCP Console.
# 4. Set the environment variables in your .env:
#    - USE_LOCAL_MOCKUP=False
#    - GOOGLE_SHEET_NAME="Your Google Sheet Name"
#    - GOOGLE_DRIVE_FOLDER_ID="Your Google Drive Folder ID"
# =======================================

# Cloud imports initialized dynamically or conditionally to avoid startup failure if credentials/packages aren't set up yet
gspread = None
googleapiclient_discovery = None
googleapiclient_http = None
Credentials = None

def _init_cloud_libraries():
    """Dynamically imports and initializes Google Cloud API client libraries."""
    global gspread, googleapiclient_discovery, googleapiclient_http, Credentials
    if gspread is None:
        import gspread
        from googleapiclient.discovery import build as google_build
        from googleapiclient.http import MediaIoBaseUpload
        from google.oauth2.service_account import Credentials as GoogleCredentials
        googleapiclient_discovery = google_build
        googleapiclient_http = MediaIoBaseUpload
        Credentials = GoogleCredentials

def _get_cloud_credentials():
    """Attempts to load credentials from credentials.json in the project root."""
    _init_cloud_libraries()
    creds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "credentials.json")
    if not os.path.exists(creds_path):
        raise FileNotFoundError(
            f"Credentials file not found at '{creds_path}'. "
            "Please add your service account credentials.json to run in Cloud Production Mode."
        )
    
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    return Credentials.from_service_account_file(creds_path, scopes=scopes)

# Local configurations
LOCAL_KML_DIR = "local_kml_outputs"

def sanitize_worksheet_name(name: str) -> str:
    """Sanitizes the string to be a valid Google Sheets worksheet title."""
    if not name:
        return "Default"
    # Replace forbidden characters with spaces
    for char in ['\\', '/', '?', '*', ':', '[', ']']:
        name = name.replace(char, ' ')
    # Strip double spaces and limit length
    name = " ".join(name.split())
    # Google Sheet tabs must not be empty and are limited to 100 characters. 
    # Truncating to 30 characters for premium dashboard readability.
    return name[:30].strip() if name else "Default"

def list_available_queries() -> list[str]:
    """Retrieves all query/sheet titles currently stored in the system."""
    if config.USE_LOCAL_MOCKUP:
        queries = []
        if os.path.exists("."):
            for file in os.listdir("."):
                if file.startswith("data_store_") and file.endswith(".csv"):
                    # Extract query keyword from filename
                    name = file[len("data_store_"):-len(".csv")].replace("_", " ")
                    queries.append(name.title())
        return sorted(list(set(queries))) if queries else ["Default"]
    else:
        try:
            creds = _get_cloud_credentials()
            client = gspread.authorize(creds)
            try:
                sh = client.open(config.GOOGLE_SHEET_NAME)
                # Filter out default blank Sheet1 if we have other sheets
                sheets = [w.title for w in sh.worksheets()]
                return sheets if sheets else ["Default"]
            except Exception:
                return ["Default"]
        except Exception:
            return ["Default"]

def load_event_data(worksheet_name: str = None) -> pd.DataFrame:
    """Loads spatiotemporal event records from the configured storage (Local CSV or Google Sheet)."""
    columns = ["Title", "Timestamp", "Latitude", "Longitude", "Summary", "Source_URLs", "Ingested_At"]
    target_tab = sanitize_worksheet_name(worksheet_name) if worksheet_name else "Default"
    
    if config.USE_LOCAL_MOCKUP:
        csv_filename = f"data_store_{target_tab.replace(' ', '_').lower()}.csv"
        if os.path.exists(csv_filename):
            try:
                df = pd.read_csv(csv_filename)
                # Ensure correct columns exist
                for col in columns:
                    if col not in df.columns:
                        df[col] = None
                return df
            except Exception as e:
                print(f"Error reading local CSV data from '{csv_filename}': {e}")
                return pd.DataFrame(columns=columns)
        else:
            return pd.DataFrame(columns=columns)
    else:
        # === LOCAL TO CLOUD TRANSITION BLOCK ===
        # Cloud data retrieval from Google Sheet
        try:
            creds = _get_cloud_credentials()
            client = gspread.authorize(creds)
            try:
                sh = client.open(config.GOOGLE_SHEET_NAME)
            except gspread.exceptions.SpreadsheetNotFound:
                # If sheet does not exist, return an empty DataFrame (it will be created on save)
                return pd.DataFrame(columns=columns)
            
            try:
                worksheet = sh.worksheet(target_tab)
            except gspread.exceptions.WorksheetNotFound:
                return pd.DataFrame(columns=columns)
            
            # Use get_all_values() to safely handle blank/empty sheets without raising an error
            all_values = worksheet.get_all_values()
            if not all_values:
                return pd.DataFrame(columns=columns)
                
            headers = all_values[0]
            if not headers or not any(headers):
                return pd.DataFrame(columns=columns)
                
            rows = all_values[1:]
            df = pd.DataFrame(rows, columns=headers)
            
            # Ensure all expected columns are present
            for col in columns:
                if col not in df.columns:
                    df[col] = None
            return df
        except Exception as e:
            raise RuntimeError(f"Failed to fetch data from Google Sheet worksheet '{target_tab}': {e}")
        # =======================================

def save_event_data(new_df: pd.DataFrame, worksheet_name: str = None, overwrite: bool = False):
    """Appends new spatiotemporal event data to the storage and deduplicates. Overwrites if overwrite=True."""
    if new_df.empty:
        return
    
    target_tab = sanitize_worksheet_name(worksheet_name) if worksheet_name else "Default"
    
    if overwrite:
        existing_df = pd.DataFrame(columns=new_df.columns)
    else:
        existing_df = load_event_data(target_tab)
    
    # Combine and deduplicate by Title and Timestamp to avoid redundant records
    combined_df = pd.concat([existing_df, new_df], ignore_index=True)
    combined_df = combined_df.drop_duplicates(subset=["Title", "Timestamp"], keep="last")
    
    if config.USE_LOCAL_MOCKUP:
        csv_filename = f"data_store_{target_tab.replace(' ', '_').lower()}.csv"
        combined_df.to_csv(csv_filename, index=False)
    else:
        # === LOCAL TO CLOUD TRANSITION BLOCK ===
        # Syncing local events DataFrame to a Google Sheet
        try:
            creds = _get_cloud_credentials()
            client = gspread.authorize(creds)
            
            try:
                sh = client.open(config.GOOGLE_SHEET_NAME)
            except gspread.exceptions.SpreadsheetNotFound:
                # Create sheet if missing
                sh = client.create(config.GOOGLE_SHEET_NAME)
                
            try:
                worksheet = sh.worksheet(target_tab)
            except gspread.exceptions.WorksheetNotFound:
                # Create worksheet with 1000 rows and 20 columns
                worksheet = sh.add_worksheet(title=target_tab, rows=1000, cols=20)
            
            # Format and prepare the values to write
            headers = combined_df.columns.tolist()
            # Clean dataframe values to native strings/numbers for sheet cells
            rows = [headers] + combined_df.values.tolist()
            
            # Update all cells in the sheet
            worksheet.clear()
            worksheet.update(rows)
            
            # Remove the default Sheet1 tab if it is empty and we just added a new sheet
            try:
                sheet1 = sh.worksheet("Sheet1")
                if len(sheet1.get_all_values()) == 0 and len(sh.worksheets()) > 1:
                    sh.del_worksheet(sheet1)
            except Exception:
                pass
        except Exception as e:
            raise RuntimeError(f"Failed to save data to Google Sheet worksheet '{target_tab}': {e}")
        # =======================================

def save_kml_asset(kml_content: str, filename: str) -> str:
    """Saves the KML map string. In Mockup mode, saves locally. In Cloud mode, uploads to Google Drive.
    
    Returns:
        str: A message indicating the storage location of the saved file.
    """
    if config.USE_LOCAL_MOCKUP:
        if not os.path.exists(LOCAL_KML_DIR):
            os.makedirs(LOCAL_KML_DIR)
        
        file_path = os.path.join(LOCAL_KML_DIR, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(kml_content)
        return f"Saved KML locally to: {os.path.abspath(file_path)}"
    else:
        # === LOCAL TO CLOUD TRANSITION BLOCK ===
        # Uploading KML map assets directly to a Google Drive folder
        try:
            import io
            creds = _get_cloud_credentials()
            drive_service = googleapiclient_discovery('drive', 'v3', credentials=creds)
            
            file_metadata = {
                'name': filename,
                'mimeType': 'application/vnd.google-earth.kml+xml'
            }
            if config.GOOGLE_DRIVE_FOLDER_ID:
                file_metadata['parents'] = [config.GOOGLE_DRIVE_FOLDER_ID]
            
            # Check if file with same name already exists in target parent folder to update or create
            query = f"name = '{filename}' and trashed = false"
            if config.GOOGLE_DRIVE_FOLDER_ID:
                query += f" and '{config.GOOGLE_DRIVE_FOLDER_ID}' in parents"
                
            results = drive_service.files().list(q=query, spaces='drive', fields='files(id, name)').execute()
            items = results.get('files', [])
            
            media = googleapiclient_http(
                io.BytesIO(kml_content.encode('utf-8')),
                mimetype='application/vnd.google-earth.kml+xml',
                resumable=True
            )
            
            if items:
                # Update existing file
                file_id = items[0]['id']
                file = drive_service.files().update(
                    fileId=file_id,
                    media_body=media,
                    fields='id'
                ).execute()
                return f"Updated KML asset on Google Drive (File ID: {file.get('id')})"
            else:
                # Create new file
                file = drive_service.files().create(
                    body=file_metadata,
                    media_body=media,
                    fields='id'
                ).execute()
                return f"Uploaded new KML asset to Google Drive (File ID: {file.get('id')})"
        except Exception as e:
            raise RuntimeError(f"Failed to upload KML asset to Google Drive: {e}")
        # =======================================

def rename_worksheet(old_name: str, new_name: str):
    """Renames a worksheet tab in Google Sheets or a query CSV file locally."""
    sanitized_old = sanitize_worksheet_name(old_name)
    sanitized_new = sanitize_worksheet_name(new_name)
    
    if sanitized_old == sanitized_new:
        return
        
    if config.USE_LOCAL_MOCKUP:
        old_filename = f"data_store_{sanitized_old.replace(' ', '_').lower()}.csv"
        new_filename = f"data_store_{sanitized_new.replace(' ', '_').lower()}.csv"
        if os.path.exists(old_filename):
            os.rename(old_filename, new_filename)
    else:
        try:
            creds = _get_cloud_credentials()
            client = gspread.authorize(creds)
            sh = client.open(config.GOOGLE_SHEET_NAME)
            worksheet = sh.worksheet(sanitized_old)
            worksheet.update_title(sanitized_new)
        except Exception as e:
            raise RuntimeError(f"Failed to rename Google Sheet worksheet from '{sanitized_old}' to '{sanitized_new}': {e}")

def delete_worksheet(name: str):
    """Deletes a worksheet tab in Google Sheets or a query CSV file locally."""
    sanitized_name = sanitize_worksheet_name(name)
    
    if config.USE_LOCAL_MOCKUP:
        filename = f"data_store_{sanitized_name.replace(' ', '_').lower()}.csv"
        if os.path.exists(filename):
            os.remove(filename)
    else:
        try:
            creds = _get_cloud_credentials()
            client = gspread.authorize(creds)
            sh = client.open(config.GOOGLE_SHEET_NAME)
            
            # Find worksheet to delete
            worksheet = sh.worksheet(sanitized_name)
            
            # If this is the only worksheet, we must create a default one first
            all_sheets = sh.worksheets()
            if len(all_sheets) <= 1:
                # Add default sheet
                sh.add_worksheet(title="Default", rows=1000, cols=20)
                
            sh.del_worksheet(worksheet)
        except Exception as e:
            raise RuntimeError(f"Failed to delete Google Sheet worksheet '{sanitized_name}': {e}")
