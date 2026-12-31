# Odojo guide

For developers setting up Odoo for the first time. It explains what Odojo put on your computer, why Odoo needs each piece, and how to get from an empty folder to your first module.

## 1. Start Odojo

| System | How |
|------------------|-------------------------------------------------------------------------------------------------------------------------|
| Windows 10 or 11 | Download [`Odojo-Setup.exe`](https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/Odojo-Setup.exe) and run it once, then open **Odojo** from the Start menu or the desktop shortcut.                            |
| Ubuntu or Debian | Download [`odojo-linux.tar.gz`](https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz), extract it, open a terminal in the `odojo` folder and run `bash install-linux.sh` once. Odojo then appears in your applications menu. |

Odojo opens in its own window. Pick a version and click Install. Closing the window closes Odojo; Odoo servers you started keep running until you stop them.

## 2. What gets installed, and why

Odoo is not one program. It is a Python application that talks to a database and calls a few helper tools. A working setup needs all of these:

| Piece                        | What it does for Odoo                                                                                                                | How Odojo installs it                                                                                                                           |
|------------------------------|--------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| Git                          | Downloads the Odoo source code, one branch per version (`18.0`, `19.0`). You will also use it for your own modules.                  | Windows: winget. Linux: apt.                                                                                                                    |
| PostgreSQL                   | The database server. Each Odoo database (your company data, your test data) is a PostgreSQL database.                                | Windows: PostgreSQL 16 through winget. If an older PostgreSQL is already there and cannot be used, Odojo adds its own on port 5433. Linux: apt. |
| Python 3.12                  | Odoo's language. Odojo creates one virtual environment per Odoo version, so the packages of Odoo 17 never mix with those of Odoo 20. | uv downloads Python and builds the environment.                                                                                                 |
| Python packages              | The libraries listed in Odoo's own `requirements.txt`: the PostgreSQL driver, the web server, PDF and Excel libraries and more.      | uv installs them into that version's environment.                                                                                               |
| wkhtmltopdf 0.12.6           | Converts HTML to PDF. Every printed report (invoice, quotation, delivery slip) goes through it.                                      | Windows: winget. Linux: the official build with patched Qt, which Odoo recommends.                                                              |
| Node.js and rtlcss           | Flips Odoo's stylesheets for right-to-left languages. Needed for Arabic. Optional otherwise.                                         | Only when you keep "Arabic support" ticked.                                                                                                     |
| Build libraries (Linux only) | C headers used while installing a few Python packages.                                                                               | apt.                                                                                                                                            |

The left side of the Odojo window shows which of these are already on your machine and their versions. Odojo supports Odoo 17.0, 18.0, 19.0 and 20.0.

### Which Odoo needs what

| Odoo | Python used | PostgreSQL  | Port | Database user |
|------|-------------|-------------|------|---------------|
| 20.0 | 3.12        | 16 or newer | 8020 | odoo20        |
| 19.0 | 3.12        | 13 or newer | 8019 | odoo19        |
| 18.0 | 3.12        | 12 or newer | 8018 | odoo18        |
| 17.0 | 3.12        | 12 or newer | 8017 | odoo17        |

Every version also needs wkhtmltopdf 0.12.2 or newer. These limits come from each version's own source code. After the download, Odojo reads them again from the source and compares them with your machine.

### Odojo tests each step

No step is trusted until it is checked. After installing, Odojo runs a real test on that version and records the result under **Health check** on the version card:

- each system tool runs, and wkhtmltopdf converts a test page to PDF,
- Odoo's database user logs in and may create databases,
- every package in `requirements.txt` is installed at Odoo's version, with no conflicts,
- Odoo creates a throwaway database, finds a module from your `custom-addons` folder, prints a PDF report and serves the login page with compiled styles,
- the throwaway database is deleted again.

Click **Run checks** any time something feels wrong. If a line fails, click **Install** again: Odojo repairs what is missing and leaves the rest alone.

## 3. Where everything lives

The workspace is `C:\odoo-dev` on Windows and `~/odoo-dev` on Linux. Each version has its own folder:

    odoo-dev/
      18.0/
        odoo/            Odoo's source code. Read it, search it, do not edit it.
        venv/            The Python environment for this version.
        custom-addons/   Your modules go here. This is where you work.
          devkit_hello/  Smallest possible module, as an example.
        odoo.conf        Settings Odoo reads at start: port, database user, addons path.
        data/            Uploaded files and sessions (the "filestore").
        logs/odoo.log    What Odoo printed when Odojo started it.
        .vscode/         Ready debug setup for VS Code.

The one line that matters most in `odoo.conf` is `addons_path`. It lists the folders Odoo scans for modules. Odojo puts Odoo's own `addons` folder and your `custom-addons` folder in it, so a module you create there shows up in Odoo.

Odoo 19 and 20 ignore an addons folder that contains no module. That is why Odojo puts the tiny example module `devkit_hello` there. Delete it once you have a module of your own.

## 4. First run: create a database

1.  Click **Start** on your version, then **Open Odoo**.
2.  Odoo shows the "create database" screen. Fill it in:
    - Master Password: `admin`
    - Database Name: something like `dev18`
    - Email and Password: your login for this database. `admin` and `admin` are fine locally.
    - Tick **Demo data**. Sample customers and products make learning much easier.
3.  Wait about a minute. Odoo logs you in.

## 5. Write your first module

1.  In Odojo, click **New module** and type a technical name such as `library_books`. Odoo's `scaffold` command creates the starter files and the folder opens.
2.  Click **Open in VS Code** (the button appears once VS Code is installed). It opens the whole version folder, so you can read Odoo's source next to your own code.
3.  Open `custom-addons/library_books/__manifest__.py`. This file describes your module: name, dependencies, and which data files to load.
4.  In Odoo, turn on developer mode: add `?debug=1` to the address, for example `http://localhost:8018/odoo?debug=1` (on Odoo 17 use `/web?debug=1`).
5.  Go to Apps, click **Update Apps List**, search for your module and click Activate.

### See your changes

| You changed                               | What to do                                                                                             |
|-------------------------------------------|--------------------------------------------------------------------------------------------------------|
| Python code                               | Restart Odoo (Stop, then Start).                                                                       |
| Models, fields, XML views, security files | Restart, then upgrade the module: Apps, your module, Upgrade. From a terminal, add `-u library_books`. |
| A new module folder                       | Apps, Update Apps List.                                                                                |

In VS Code, press **F5** to start Odoo with the debugger. That setup uses `--dev=xml,reload`, which restarts Odoo when you save a Python file and reloads XML views without an upgrade. Stop the version in Odojo first, because two servers cannot share one port.

## 6. Run Odoo yourself from a terminal

Odojo's Start button runs one command. Learn it, because you will type it on every project:

Windows (PowerShell):

    cd C:\odoo-dev\18.0\odoo
    ..\venv\Scripts\python.exe odoo-bin -c ..\odoo.conf -d dev18 -u library_books --dev=xml,reload

Linux:

    cd ~/odoo-dev/18.0/odoo
    ../venv/bin/python odoo-bin -c ../odoo.conf -d dev18 -u library_books --dev=xml,reload

| Part               | Meaning                                                              |
|--------------------|----------------------------------------------------------------------|
| `venv/.../python`  | Use this version's Python, not the system one.                       |
| `-c odoo.conf`     | Read settings from this file.                                        |
| `-d dev18`         | Work on this database.                                               |
| `-u library_books` | Upgrade this module at start. Use `-i` to install it the first time. |
| `--dev=xml,reload` | Developer conveniences: auto-restart and live XML.                   |

## 7. Several versions side by side

Install as many versions as you need. They do not interfere because each one has:

- its own folder and Python environment,
- its own port (8017 to 8020), so all of them can run at once,
- its own PostgreSQL user. Odoo only lists databases owned by its user, so Odoo 18 never tries to open an Odoo 20 database.

**Update** fetches the latest bug fixes for that version, refreshes its Python packages and runs the tests again. It refuses to run if you edited files inside `odoo/`, so nothing is overwritten. **Remove** deletes `odoo/` and `venv/` only. Your `custom-addons`, `odoo.conf` and databases stay.

## 8. When something fails

Odojo names the step that failed and shows the tool's own output. Read the last lines of the log first. Every step can be run again: click Install again and Odojo skips what is already done.

Still stuck? Click **Save report**. Odojo writes `devkit-report.txt` into the workspace folder with your tools, the check results and the full log. Send that one file to your mentor. It contains no passwords.

| What you see                                                      | Likely cause and fix                                                                                                                                        |
|-------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Windows: "The PostgreSQL already on this computer cannot be used" | Not an error. Your old PostgreSQL has an unknown password or is too old, so Odojo installs its own PostgreSQL 16 on port 5433 and leaves the old one alone. |
| Linux: Odoo needs PostgreSQL 16 or newer                          | Odoo 20 only. Upgrade PostgreSQL, or install Odoo 19 or older.                                                                                              |
| The download stops at "Receiving objects"                         | Connection dropped. Click Install again. The download restarts cleanly.                                                                                     |
| A Health check line failed                                        | Read the line: it names the problem. Click Install again to repair it.                                                                                      |
| PostgreSQL is not running                                         | Windows: open Services and start `postgresql-x64-16`. Linux: `sudo systemctl start postgresql`. Or click Install again.                                     |
| Port 8018 is already in use                                       | That version is already running, maybe from VS Code or a terminal. Stop it there.                                                                           |
| Odoo stopped right after starting                                 | Open Logs. A Python traceback usually points to a syntax error in your module or a wrong path in `odoo.conf`.                                               |
| Printing a PDF fails                                              | wkhtmltopdf is missing. Click "Check again", then Install to add it.                                                                                        |
| Arabic layout looks broken                                        | rtlcss is missing. Run Install again with "Arabic support" ticked.                                                                                          |
| Linux: "System packages need administrator rights"                | Copy the `sudo bash ...` command Odojo shows into a terminal, then click Install again.                                                                     |
| Windows: a package "had to be compiled"                           | Rare. Install Microsoft C++ Build Tools with the command shown, then Install again.                                                                         |

## 9. What Odojo changes on your computer

- Installs the system tools from section 2, and only the ones that are missing. On Windows it accepts the winget package agreements for you, and Windows asks your permission for each installer.
- Creates one PostgreSQL user per Odoo version (`odoo18` and so on) with the password `odoo`.
- On Linux, gives your own login a PostgreSQL role that may create databases and users. The exact commands are saved in `~/.odoo-devkit/system-setup.sh`. Read that file to see what ran as administrator.
- Writes inside the workspace folder and `.odoo-devkit` in your home folder. Nothing else.

<div class="note">

**Development only.** The passwords here (`odoo`, `admin`, `postgres`) are simple on purpose, for a laptop that only you use. Never deploy a server with them.

Odojo is a community tool crafted by Ebrahiem Abdellatef. It is not made or endorsed by Odoo S.A.

