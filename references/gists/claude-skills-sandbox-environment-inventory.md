# Sandbox Environment Comprehensive Inventory

**Environment:** Ubuntu 24.04.3 LTS (Noble Numbat)  
**Architecture:** x86_64  
**Kernel:** 4.4.0  
**User:** root  
**Working Directory:** /home/claude  
**Timezone:** UTC  
**Date Generated:** October 23, 2025

## System Resources

- **CPU Cores:** 4
- **Memory:** 9.0 GiB total, 9.0 GiB available
- **Disk Space:** 4.9 GB total, 4.6 GB available (at /)
- **Max Open Files:** 20,000

## Programming Languages & Interpreters

### Python 3.12.3
- **Location:** /usr/bin/python3
- **pip Version:** 24.0
- **Installation Method:** pip install with `--break-system-packages` flag required
- **Virtual Environment:** python3 -m venv available
- **Package Manager:** pip (npm-style global at /home/claude/.npm-global)

#### Key Python Libraries (Verified Working)
**Data Science & Scientific Computing:**
- numpy 2.3.3
- pandas 2.3.3
- scipy 1.16.2
- scikit-learn 1.7.2
- scikit-image 0.25.2
- sympy 1.14.0
- networkx 3.5
- matplotlib 3.10.7
- seaborn 0.13.2

**Machine Learning & AI:**
- jax 0.7.2
- jaxlib 0.7.2
- tensorflow (via onnxruntime 1.23.1)
- mediapipe 0.10.14

**Image & Video Processing:**
- opencv-python 4.11.0.86
- opencv-contrib-python 4.11.0.86
- opencv-python-headless 4.11.0.86
- pillow 11.3.0
- imageio 2.37.0
- imageio-ffmpeg 0.6.0
- Wand 0.6.13 (ImageMagick binding)

**Document Processing:**
- python-docx 1.2.0 (Word documents)
- python-pptx 1.0.2 (PowerPoint)
- openpyxl 3.1.5 (Excel)
- xlsxwriter 3.2.9 (Excel)
- reportlab 4.4.4 (PDF generation)
- pypdf 5.9.0
- pypdfium2 4.30.0
- pdfplumber 0.11.7
- pdfminer.six 20250506
- pikepdf 9.11.0
- pdf2image 1.17.0
- pdfkit 1.0.0
- camelot-py 1.0.9 (PDF table extraction)
- tabula-py 2.10.0

**Web & Data Extraction:**
- requests 2.32.5
- beautifulsoup4 4.14.2
- lxml 6.0.2
- playwright 1.55.0
- pyee 13.0.0

**OCR & Text Processing:**
- pytesseract 0.3.13

**Markdown & Documentation:**
- markdown 3.9
- markdown-it-py 4.0.0
- markitdown 0.1.3
- marko 2.2.1
- markdownify 1.2.0
- mistune 3.1.4

**Utilities:**
- Flask 3.1.2
- Jinja2 3.1.6
- click 8.3.0
- python-dotenv 1.1.1
- PyYAML 6.0.3
- psutil 7.1.0
- coloredlogs 15.0.1

**Office Document Support:**
- unoserver 3.4 (LibreOffice server)
- odfpy 1.4.1
- pyoo 1.4

**Graphics & Visualization:**
- graphviz 0.21
- freetype-py 2.3.0

### Node.js v22.20.0
- **npm Version:** 10.9.3
- **Global Package Location:** /home/claude/.npm-global

#### Global npm Packages
- typescript@5.9.3
- tsx@4.20.6
- ts-node@10.9.2
- playwright@1.56.0
- react@19.2.0
- react-dom@19.2.0
- react-icons@5.5.0
- @mermaid-js/mermaid-cli@11.12.0
- docx@9.5.1
- pptxgenjs@4.0.1
- pdf-lib@1.17.1
- pdfjs-dist@5.4.296
- sharp@0.34.4
- markdown-pdf@11.0.0
- markdown-toc@1.2.0
- markdownlint-cli@0.45.0
- markdownlint-cli2@0.18.1
- marked@16.4.0
- remark-cli@12.0.1
- remark-preset-lint-recommended@7.0.1
- graphviz@0.0.9

### Java
- **Version:** OpenJDK 21.0.8
- **Build:** 21.0.8+9-Ubuntu-0ubuntu124.04.1
- **VM:** OpenJDK 64-Bit Server VM

### Perl
- **Version:** 5.38.2

### Other Languages
- **Ruby:** Not installed
- **Go:** Not installed
- **Rust:** Not installed
- **PHP:** Not installed

## Browser Automation

### Playwright 1.56.0
- **Python:** playwright 1.55.0 (Python library)
- **Node.js:** playwright@1.56.0 (CLI)
- **Browsers:** Not pre-installed (can be installed on-demand with `playwright install`)
- **Supported browsers:** Chromium, Firefox, WebKit

**Note:** Browsers must be installed during runtime with network access to download.

## System Tools & Utilities

### Version Control
- **Git:** 2.43.0
- **git-lfs:** Not installed
- **svn:** Not installed

### Network Tools
- **curl:** 8.5.0 with OpenSSL/3.0.13
- **wget:** 1.21.4
- **netcat (nc):** OpenBSD netcat (Debian patchlevel 1.226-1ubuntu2)
- **ssh:** Not installed
- **telnet:** Not installed
- **rsync:** Not installed
- **nmap:** Not installed
- **ping/traceroute/dig:** Not installed

**Network Configuration Note:** The sandbox has restricted network access. Allowed domains are whitelisted (see documentation for details).

### Compression & Archiving
- **zip:** 3.0
- **unzip:** 6.00
- **tar:** GNU tar 1.35
- **gzip:** 1.12
- **bzip2:** 1.0.8
- **xz:** 5.4.5
- **7z:** Not installed

### Compilers & Build Tools
- **gcc:** 13.3.0
- **g++:** 13.3.0
- **make:** GNU Make 4.3
- **cmake:** Not installed

### Text Processing
- **sed:** GNU sed 4.9
- **awk:** mawk 1.3.4
- **grep:** GNU grep 3.11
- **jq:** Not installed
- **yq:** Not installed
- **xmllint:** libxml version 20914

### File Utilities
- **find:** GNU findutils 4.9.0
- **file:** file-5.45
- **diff:** GNU diffutils 3.10
- **patch:** GNU patch 2.7.6
- **stat:** GNU coreutils 9.4
- **locate:** Not installed
- **tree:** Not installed

### Media Processing

#### FFmpeg 6.1.1
- Full FFmpeg suite with codec support
- **ffprobe:** Available for media analysis

#### ImageMagick 6.9.12-98 Q16
- **convert, mogrify, identify:** Available
- **Wand (Python):** 0.6.13 (Python bindings)

#### Other Image Tools
- **pngquant:** Not installed
- **optipng:** Not installed
- **gifsicle:** Not installed

#### Audio Tools
- **sox:** Not installed
- **sounddevice (Python):** 0.5.2

### Document Processing

#### LibreOffice 24.2.7.2
- Full office suite available via command line
- **unoserver:** 3.4 (Python server for LibreOffice automation)

#### Pandoc 3.1.3
- Universal document converter
- Supports: Markdown, HTML, LaTeX, DOCX, ODT, PDF, and more

#### PDF Tools
- **pdfinfo, pdftoppm, pdftotext:** poppler-utils 24.02.0
- **qpdf:** 11.9.0
- **pdftk:** 3.3.3 (Java port)
- **wkhtmltopdf:** 0.12.6 (HTML to PDF)

#### Tesseract OCR 5.3.4
- Optical Character Recognition
- **pytesseract (Python):** 0.3.13

### Visualization & Diagrams
- **Graphviz (dot):** 2.43.0
- **graphviz (Python):** 0.21
- **mermaid-cli (Node):** 11.12.0
- **PlantUML:** Not installed
- **Ditaa:** Not installed

### Database Clients
- **sqlite3:** Not installed
- **mysql:** Not installed
- **psql:** Not installed
- **mongo:** Not installed
- **redis-cli:** Not installed

**Note:** Database connections would need to be established via Python/Node libraries.

### Security & Cryptography
- **openssl:** OpenSSL 3.0.13
- **CA Certificates:** 298 certificates in /etc/ssl/certs/
- **keytool:** Available (Java)

### Package Managers
- **apt:** 2.8.3
- **dpkg:** 1.22.6
- **pip:** 24.0 (Python)
- **npm:** 10.9.3 (Node.js)
- **pipx:** 1.4.3 (Python app installer)

**Important pip Note:** Always use `--break-system-packages` flag:
```bash
pip install package_name --break-system-packages
```

## Shell & Core Utilities

### Bash 5.2.21
- **Default shell:** bash
- **sh:** Available (dash)
- **zsh:** Not installed

### GNU Coreutils 9.4
Complete set including:
- File operations: ls, cp, mv, rm, mkdir, touch, chmod, chown, ln
- Text operations: cat, head, tail, cut, tr, sort, uniq, wc, grep, sed
- System info: date, env, whoami, hostname, uname
- Math: expr, factor, bc (1.07.1)
- Others: seq, sleep, timeout, yes, basename, dirname, readlink

### Process Management
- **ps, top, pkill:** procps-ng 4.0.4
- **htop:** Not installed
- **watch:** 4.0.4

### Checksums
- **md5sum, sha256sum, sha512sum:** GNU coreutils 9.4

### Encoding Tools
- **iconv:** Ubuntu GLIBC 2.39
- **base64:** GNU coreutils 9.4
- **xxd:** Not installed
- **hexdump:** Not installed

### Terminal & Multiplexers
- **screen:** Not installed
- **tmux:** Not installed

### Scheduling
- **cron:** Not available
- **at:** Not available

### Text Editors
- **nano, vim, emacs, vi:** Not installed

**Note:** The environment uses programmatic file operations (create_file, str_replace, view tools) instead of interactive editors.

## Directory Structure

### Working Directories
```
/home/claude/          # Main working directory
  ├── .cache/          # Cache directory
  ├── .config/         # Configuration
  ├── .local/          # Local data
  ├── .npm/            # npm cache
  └── .npm-global/     # Global npm packages

/mnt/
  ├── skills/          # Skill packages directory
  │   ├── public/      # Public skills (docx, pdf, pptx, xlsx)
  │   ├── examples/    # Example skills
  │   └── user/        # User-created skills
  └── user-data/       # User file system
      ├── uploads/     # Files uploaded by user
      └── outputs/     # Files to share with user
```

### File System Notes
- **Working directory for temporary files:** /home/claude
- **User uploads:** /mnt/user-data/uploads (read-only from user perspective)
- **Output files:** /mnt/user-data/outputs (files here are accessible via computer:// links)
- **File system reset:** The environment resets between tasks

## Fonts

### TrueType Fonts (/usr/share/fonts/truetype/)
- Baskerville
- Crosextra
- DejaVu
- fonts-japanese-gothic.ttf
- FreeFont
- Google Fonts collection
- Liberation
- LibreOffice
- Noto
- WQY

### OpenType Fonts (/usr/share/fonts/opentype/)
- IPA Font Gothic
- Noto
- Porson
- TLWG
- Unifont

## Skills System

### Skill Creation Tools
Located in `/mnt/skills/examples/skill-creator/scripts/`:
- **init_skill.py:** Initialize new skill structure
- **package_skill.py:** Package skill into .skill file

### Available Skills
**Public Skills:**
- docx (Word document processing)
- pdf (PDF manipulation)
- pptx (PowerPoint creation)
- xlsx (Excel spreadsheet processing)

**Example Skills:**
- algorithmic-art
- artifacts-builder
- brand-guidelines
- canvas-design
- internal-comms
- mcp-builder
- single-cell-rna-qc
- skill-creator
- slack-gif-creator
- theme-factory

**User Skills:**
- mermaid-diagrams

## Network Configuration

### Network Access Status
- **Status:** Enabled
- **Access Control:** Domain allowlist (whitelist-based)
- **Default Setting:** "Package managers only" mode

### Base Whitelisted Domains (14)

These domains are accessible by default without additional configuration:

**Package Repositories (10 domains):**
- Python/PyPI: `pypi.org`, `pythonhosted.org`, `files.pythonhosted.org`
- Node.js/npm: `npmjs.com`, `npmjs.org`, `www.npmjs.com`, `www.npmjs.org`, `registry.npmjs.org`, `registry.yarnpkg.com`, `yarnpkg.com`

**System & Security (2 domains):**
- `archive.ubuntu.com` - Ubuntu package archives
- `security.ubuntu.com` - Ubuntu security updates

**Development (1 domain):**
- `github.com` - GitHub repositories and content

**Anthropic Services (1 domain):**
- `api.anthropic.com` - Anthropic API endpoints

### Adding Custom Domains

Users can extend network access through the settings interface:

**How to add domains:**
1. Navigate to Claude Settings -> Capabilities
2. Under "Additional allowed domains", enter the domain
3. Click "Add" to whitelist

Or select 'All domains' (not recommended)

**Common domains to add manually:**
- `cdn.playwright.dev` - Playwright CDN resources
- `playwright.download.prss.microsoft.com` - Playwright browser binaries
- `googlechromelabs.github.io` - Chrome Labs tools
- `storage.googleapis.com` - Google Cloud Storage
- `edgedl.me.gvt1.com` - Google Edge downloads
- API endpoints for external services
- Documentation sites
- Data sources

### Network Limitations

**Not accessible without explicit whitelisting:**
- Most public websites and APIs
- Documentation sites (Stack Overflow, MDN, etc.)
- Cloud providers (AWS, Azure, etc.)
- Database services
- Social media platforms
- News and content sites

**Network diagnostic tools not available:**
- ping, traceroute, dig, nslookup
- ssh, telnet
- Network interface configuration tools

### Error Handling

When access is blocked:
- The egress proxy returns an `x-deny-reason` header
- Connection attempts will timeout or fail
- Error messages indicate network restrictions

**Testing domain accessibility:**
```bash
# Using curl
curl -I https://example.com

# Will show:
# - HTTP status if accessible
# - Connection error if blocked
```

## Limitations & Restrictions

### Network
- **Domain whitelist enforced:** See "Network Configuration" section above for complete details
- **14 base domains:** Package managers (npm, PyPI), GitHub, Ubuntu repos, Anthropic API
- **Custom domains can be added:** Users can whitelist additional domains through settings
- **No network diagnostic tools:** No ping, ssh, telnet, traceroute, dig
- **Testing recommended:** Verify domain accessibility before relying on external resources

### System
- **No interactive editors:** Use programmatic file tools instead
- **No desktop environment:** Command-line only
- **No systemd services:** Limited process management
- **No cron/scheduling:** Tasks run synchronously
- **Root access:** Running as root, but with containerization restrictions

### Database
- **No pre-installed database clients:** Must use Python/Node libraries
- **No local database servers:** Would need external connections

### Missing Common Tools
- Ruby, Go, Rust, PHP interpreters
- jq, yq for JSON/YAML processing
- ssh, rsync for remote operations
- 7z compression
- htop for process monitoring
- IPython, Jupyter for interactive Python
- git-lfs for large files
- cmake for building
- Development: black, pylint, pytest for Python

## Best Practices

### File Operations
1. **Create files in /home/claude first** for working/temporary files
2. **Copy final outputs to /mnt/user-data/outputs/** for user access
3. **Use computer:// links** to share files with users

### Python Package Installation
```bash
pip install package_name --break-system-packages
```

### Playwright Browser Installation
```bash
playwright install chromium  # or firefox, webkit
```

### Network Operations
- Use curl or wget for HTTP requests
- Python's requests library for API calls
- **Always check domain whitelist first:** Review if the domain is whitelisted before attempting connections
- **Test domain accessibility:** Use curl or requests to verify access before building dependencies
- **Plan for network restrictions:** Design skills to work with whitelisted domains or handle upload alternatives
- **Document required domains:** If a skill needs additional domains, list them clearly in skill documentation

### Document Processing
- LibreOffice for complex conversions
- Pandoc for markdown/format conversions
- Specialized Python libraries for programmatic manipulation

### Performance
- 4 CPU cores available for parallel processing
- 9 GB RAM available
- Temporary files should be cleaned up to manage disk space

## Version Information Summary

| Tool | Version |
|------|---------|
| Ubuntu | 24.04.3 LTS |
| Python | 3.12.3 |
| Node.js | 22.20.0 |
| Java | OpenJDK 21.0.8 |
| Perl | 5.38.2 |
| Git | 2.43.0 |
| FFmpeg | 6.1.1 |
| ImageMagick | 6.9.12-98 |
| Pandoc | 3.1.3 |
| LibreOffice | 24.2.7.2 |
| Tesseract | 5.3.4 |
| Graphviz | 2.43.0 |
| OpenSSL | 3.0.13 |
| GNU Coreutils | 9.4 |
| Bash | 5.2.21 |
| gcc/g++ | 13.3.0 |
| GNU Make | 4.3 |

---

**Note:** This inventory represents the baseline environment. Additional packages can be installed at runtime using pip (with --break-system-packages), npm, or apt-get, subject to network restrictions.