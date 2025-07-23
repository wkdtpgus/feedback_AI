#!/usr/bin/env python3
"""
Simple HTTP server to serve the web interface
"""

import http.server
import socketserver
import os
import webbrowser
from pathlib import Path

def main():
    # Change to web directory
    web_dir = Path("src/web")
    if web_dir.exists():
        os.chdir(web_dir)
        print(f"📁 Serving files from: {web_dir.absolute()}")
    else:
        print("❌ Web directory not found!")
        return
    
    PORT = 3000
    
    class CORSHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            super().end_headers()
        
        def do_OPTIONS(self):
            self.send_response(200)
            self.end_headers()
    
    with socketserver.TCPServer(("", PORT), CORSHTTPRequestHandler) as httpd:
        print(f"🌐 Web server running at: http://localhost:{PORT}")
        print(f"📄 Main page: http://localhost:{PORT}/index-optimized.html")
        print("🚀 Make sure API server is running at: http://localhost:8000")
        print()
        print("Press Ctrl+C to stop the server")
        
        # Optionally open browser
        try:
            webbrowser.open(f"http://localhost:{PORT}/index-optimized.html")
        except:
            pass
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n👋 Web server stopped")

if __name__ == "__main__":
    main()