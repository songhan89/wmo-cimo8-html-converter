# Linux Deployment Guide - WMO CIMO Guide 8 Reader

This guide provides step-by-step instructions for deploying the WMO CIMO Guide 8 reader on a Linux server (Ubuntu/Debian recommended).

## Architecture Overview

The application consists of:
1.  **Frontend**: A React/Vite Single Page Application (SPA).
2.  **Data Processing Layer**: A Python-based extraction system that converts PDFs into JSON and assets.
3.  **Static Files**: Processed content and original PDFs served via a web server.

---

## 1. Prerequisites

Ensure your server has the following installed:

-   **Git**: To clone the repository.
-   **Node.js (18+) & npm**: To build and serve the frontend.
-   **Python (3.8+)**: To process the PDFs.
-   **Cloudflared**: The Cloudflare Tunnel daemon.
-   **PM2**: To keep the server running in the background.
    ```bash
    sudo apt update
    sudo apt install -y build-essential python3-venv nodejs npm
    sudo npm install -g pm2 serve
    ```

---

## 2. Server Setup & Cloning

1.  **Clone the repository**:
    ```bash
    cd /home/ubuntu
    git clone https://github.com/your-username/wmo-cimo8.git
    cd wmo-cimo8
    ```

2.  **Set up Python Environment**:
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    pip install pdfplumber pillow
    ```

3.  **Set up Node.js Environment**:
    ```bash
    cd wmo-reader
    npm install
    ```

---

## 3. Configuration

### Environment Variables
The application requires a Gemini API key for the AI summary and chat features.

1.  Create a `.env` file in the `wmo-reader/` directory:
    ```bash
    cd /home/ubuntu/wmo-cimo8/wmo-reader
    nano .env
    ```

2.  Add your API key:
    ```env
    VITE_GEMINI_API_KEY=your_gemini_api_key_here
    ```

---

## 4. Processing Content & Building

1.  **Ensure PDFs are in `resources/`**:
    Upload your WMO CIMO Guide PDFs to `/home/ubuntu/wmo-cimo8/resources/`.

2.  **Run the update script**:
    ```bash
    cd /home/ubuntu/wmo-cimo8
    chmod +x update_content.sh
    ./update_content.sh
    ```

3.  **Build the Production Bundle**:
    ```bash
    cd /home/ubuntu/wmo-cimo8/wmo-reader
    npm run build
    ```

---

## 5. Serving Locally with PM2

Since you are using Cloudflare Tunnel, we need to serve the `dist` folder on a local port.

1.  **Start the static server using PM2**:
    ```bash
    cd /home/ubuntu/wmo-cimo8/wmo-reader
    pm2 start "serve -s dist -l 3000" --name wmo-guide
    ```
    *This serves the app on `http://localhost:3000` and ensures it restarts on crashes or reboots.*

2.  **Verify local access**:
    ```bash
    curl http://localhost:3000
    ```

---

## 6. Cloudflare Tunnel Setup

1.  **Authenticate cloudflared** (if not done):
    ```bash
    cloudflared tunnel login
    ```

2.  **Create a tunnel**:
    ```bash
    cloudflared tunnel create wmo-guide-tunnel
    ```

3.  **Configure the tunnel**:
    Create or edit `~/.cloudflared/config.yml`:
    ```yaml
    tunnel: <TUNNEL_ID>
    credentials-file: /home/ubuntu/.cloudflared/<TUNNEL_ID>.json

    ingress:
      - hostname: wmo-guide.example.com
        service: http://localhost:3000
      - service: http_status:404
    ```

4.  **Route the DNS**:
    ```bash
    cloudflared tunnel route dns wmo-guide-tunnel wmo-guide.example.com
    ```

5.  **Run the tunnel**:
    ```bash
    pm2 start "cloudflared tunnel run wmo-guide-tunnel" --name cf-tunnel
    ```

---

## 7. Maintenance & Updates

### Updating Content
1.  Upload new PDFs to `resources/`.
2.  Run `./update_content.sh`.
3.  Rebuild: `cd wmo-reader && npm run build`.
4.  *The `serve` process via PM2 will immediately pick up the changes from the `dist` folder.*

### Saving PM2 State
To ensure everything starts on system reboot:
```bash
pm2 save
pm2 startup
```
