# 🚀 selenium-chrome-profile-manager

![Python](https://img.shields.io/badge/Python-3.8+-blue?style=for-the-badge&logo=python)
![Selenium](https://img.shields.io/badge/Selenium-Automation-green?style=for-the-badge&logo=selenium)
![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey?style=for-the-badge&logo=windows)

> A production-ready Python utility for managing Chrome profiles in Selenium automation workflows.
> Prevents `WinError 32` file lock errors on Windows by automatically detecting and terminating
> Chrome processes before profile cloning operations.

---

## ✨ Features

- 🔍 Auto-detects running Chrome processes before any profile operation
- 🛑 Gracefully terminates Chrome with force-kill fallback for stragglers
- 📁 Safe profile cloning with full file lock prevention
- 🖥️ CLI interface for easy integration into existing automation pipelines
- 📋 Detailed step-by-step logging at every stage
- ⚡ Built for Windows production environments

---

## 📦 Installation

```bash
git clone https://github.com/PROJECTAPOLLODEV/selenium-chrome-profile-manager.git
cd selenium-chrome-profile-manager
pip install -r requirements.txt
```

---

## 🚀 Usage

```bash
python chrome_profile_manager.py \
  --profile-source "C:\Users\your-username\AppData\Local\Google\Chrome\User Data\Default" \
  --profile-dest "C:\automation\chrome-profile\Default"
```

Optional flags:

```bash
# Wipe and re-clone the destination profile
python chrome_profile_manager.py --profile-source ... --profile-dest ... --fresh-clone

# Smoke-test the cloned profile by launching Selenium Chrome against it
python chrome_profile_manager.py --profile-source ... --profile-dest ... --launch-demo
```

---

## 🔧 How It Works

1. Scans for any running `chrome.exe` processes
2. If found — logs detection and gracefully terminates each process
3. Waits up to 5 seconds, force-kills any stragglers
4. Polls until all Chrome processes are fully gone
5. Clones the source profile to the destination path
6. Launches Selenium using the cloned profile

---

## 📋 Requirements

- Python 3.8+
- psutil
- selenium
- Windows OS

---

## 📄 License

MIT — free to use, modify, and distribute.

---

## 👤 Author

**Apollo Von Scherzer** — [@PROJECTAPOLLODEV](https://github.com/PROJECTAPOLLODEV)
