<p align="center"><img src="docs/images/banner.png" alt="Odojo: where Odoo developers train" width="100%"></p>

<h1 align="center">Odojo</h1>

<p align="center"><b>Where Odoo developers train.</b><br>
Odoo Community 17, 18, 19 and 20 on your own machine. One click per version, every step tested.</p>

<p align="center">
  <a href="https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/Odojo-Setup.exe"><img alt="Download for Windows" src="https://img.shields.io/badge/Download-Windows%2010%20%2F%2011-0E6B5C?style=for-the-badge"></a>
  <a href="https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz"><img alt="Download for Linux" src="https://img.shields.io/badge/Download-Ubuntu%20%2F%20Debian-12302C?style=for-the-badge&logo=linux&logoColor=white"></a>
</p>

<p align="center">
  <a href="docs/GUIDE.md">Full guide</a> &nbsp;|&nbsp;
  <a href="README.ar.md">العربية</a> &nbsp;|&nbsp;
  <a href="docs/DEVELOPMENT.md">How it is built</a>
</p>

---

## Why

Your first Odoo setup should not cost you a week. Python versions, PostgreSQL users, wkhtmltopdf, addons paths:
each one fails in its own way, and none of it is what you came to learn.

Odojo sets all of it up, **tells you what it installed and why**, and proves it works before it says "done".
Then it puts you in your `custom-addons` folder so you can write your first module.

## Download

| System | Download | Then |
| --- | --- | --- |
| Windows 10 / 11 | [**Odojo-Setup.exe**](https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/Odojo-Setup.exe) | Run it, then open Odojo from the Start menu |
| Ubuntu / Debian | [**odojo-linux.tar.gz**](https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz) | Extract, then `bash odojo/install-linux.sh` |

Linux, in one line:

```bash
curl -L https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz | tar xz && bash odojo/install-linux.sh
```

> **Windows shows "Windows protected your PC"?** The installer is not code-signed yet. Click **More info**, then
> **Run anyway**. The full source is in this repository if you want to read what it does first.

## What you get

- **One click per version.** Odoo 17.0, 18.0, 19.0 and 20.0, each with its own folder, Python environment,
  database user and port, so they all run side by side.
- **Everything Odoo needs, installed for you.** Git, PostgreSQL, Python, wkhtmltopdf, and Node.js with rtlcss for
  Arabic. Only what is missing gets installed.
- **A reason for every piece.** The "This machine" page explains what each tool does for Odoo.
- **Proof, not hope.** After installing, Odojo creates a throwaway database, prints a PDF report, loads the login
  page and checks that Odoo sees your modules. 22 checks per version.
- **Straight to your code.** Open your `custom-addons` folder, open VS Code with a ready debug setup, or create
  a new module from the app.
- **English and Arabic.** The whole interface and the guide, with a right-to-left layout.
- **Self-repairing.** If something breaks later, "Run checks" names the problem and "Install" fixes it.
- **A report for your mentor.** One click writes a file with your tools, check results and the full log.

<p align="center"><img src="docs/images/odojo-en.png" alt="Odojo with Odoo 18.0 installed and running" width="49%"> <img src="docs/images/odojo-ar.png" alt="Odojo in Arabic" width="49%"></p>

## Versions

| Odoo | Python it accepts | Odojo uses | PostgreSQL | Port |
| --- | --- | --- | --- | --- |
| 20.0 | 3.12 to 3.14 | 3.12 | 16 or newer | 8020 |
| 19.0 | 3.10 to 3.14 | 3.12 | 13 or newer | 8019 |
| 18.0 | 3.10 to 3.14 | 3.12 | 12 or newer | 8018 |
| 17.0 | 3.10 to 3.14 | 3.12 | 12 or newer | 8017 |

These limits are read from each Odoo branch's own source code, then checked against your machine.

## Your first ten minutes

1. Install Odojo and open it.
2. Click **Install** on a version. Watch the six steps: system tools, database user, source code, Python
   packages, configuration, test run.
3. Click **Start**, then **Open Odoo**. Create a database. The master password is `admin`.
4. Click **New module**, type a name such as `library_books`.
5. In Odoo, turn on developer mode, update the apps list and activate your module.

The [full guide](docs/GUIDE.md) covers each step, the folder layout, running Odoo from a terminal, and what to do
when something fails. [الدليل بالعربية](docs/GUIDE.ar.md).

## Tested

| Where | What | Result |
| --- | --- | --- |
| Windows 11 | Odoo 17, 18, 19 and 20 with Arabic support | 22 of 22 checks pass on each; Start, Stop and New module pass |
| Windows 11 | Old PostgreSQL with an unknown password already installed | Odojo adds its own PostgreSQL 16 on port 5433 and leaves the old one alone |
| Ubuntu 24.04 | Odoo 17, 18, 19 and 20 from a clean machine | 22 of 22 checks pass on each |
| Ubuntu 24.04 | Stopped PostgreSQL, changed database password, interrupted download, emptied modules folder | Detected, explained, and repaired by clicking Install again |

Not tested yet: the Windows installer package itself (the install engine is what was tested), a Windows machine
with nothing preinstalled, and the graphical password prompt on Linux.
If something fails on your machine, click **Save a report** and open an issue with that file.

## Questions

**Is this an official Odoo product?** No. Odojo is a community tool. It is not made or endorsed by Odoo S.A.
It downloads Odoo Community from Odoo's public repository.

**Will it touch the PostgreSQL I already have?** It only adds one database user per Odoo version. If it cannot
use your PostgreSQL, on Windows it installs its own on a different port and leaves yours alone.

**Where is my work?** In `custom-addons` inside each version's folder (`C:\odoo-dev\18.0\custom-addons` or
`~/odoo-dev/18.0/custom-addons`). Removing or updating a version never deletes it.

**How do I remove everything?** Windows: uninstall Odojo from the Start menu and answer Yes. Linux:
`bash ~/.local/share/odojo/start.sh --uninstall`. Both list what will be deleted and ask first.

**Can I use these passwords on a server?** No. `odoo`, `admin` and `postgres` are simple on purpose, for a laptop
that only you use.

**Odoo Enterprise? macOS?** Not yet. Community edition on Windows and Ubuntu/Debian only.

## Build it yourself

```bash
sudo apt install nsis
bash scripts/build.sh      # writes dist/Odojo-Setup.exe and dist/odojo-linux.tar.gz
```

Design decisions, the install pipeline and the test matrix are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## License and credits

[MIT](LICENSE). Crafted by **Ebrahiem Abdellatef**.

Odoo is a trademark of Odoo S.A. Odojo is an independent community project.
