"""Starts the newsroom: picks a roomy drive, fetches the scan-reading data once, opens the dashboard."""
import os, shutil, urllib.request
from . import store                                    # reads .env
TESS = 'https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/eng.traineddata'
def home():
    if os.environ.get('REDACTED_HOME'): return os.environ['REDACTED_HOME']
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.name == 'nt' and os.path.isdir('D:\\') and shutil.disk_usage('D:\\').free > shutil.disk_usage(here).free: return 'D:\\redacted_newsroom'
    return os.path.join(here, 'newsroom_data')
def main():
    h = os.environ['REDACTED_HOME'] = home(); store.HOME = h; os.makedirs(h, exist_ok=True); t = os.path.join(h, 'tessdata'); f = os.path.join(t, 'eng.traineddata')
    if not os.path.isfile(os.path.join(os.environ.get('TESSDATA_PREFIX', ''), 'eng.traineddata')):
        if not os.path.isfile(f):
            os.makedirs(t, exist_ok=True); print('Fetching the data for reading scanned pages (4 MB, once)', flush=True)
            try: urllib.request.urlretrieve(TESS, f + '.part'); os.replace(f + '.part', f)
            except OSError as e: print('Could not fetch it, so scanned pages will wait in the locked drawer:', e)
        os.environ['TESSDATA_PREFIX'] = t
    print('Newsroom files:', h, f'({shutil.disk_usage(h).free / 1e9:.0f} GB free)', flush=True)
    import uvicorn, threading, webbrowser
    from .app import app
    print('Producer dashboard: http://127.0.0.1:8010', flush=True); print('Drop records into:', os.path.join(h, 'inbox'), flush=True)
    if not os.environ.get('ANTHROPIC_API_KEY'): print('No Claude API key yet. Pages will be read and counted, but no scenes written. Add it to .env', flush=True)
    if os.environ.get('REDACTED_NO_BROWSER') != '1': threading.Timer(1.5, lambda: webbrowser.open('http://127.0.0.1:8010')).start()
    uvicorn.run(app, host='127.0.0.1', port=8010, log_level='warning')
if __name__ == '__main__': main()
