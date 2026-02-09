# IDE Configuration Guide for AXIOM Urban

This guide provides detailed configuration instructions for using the AXIOM Urban development environment with various IDEs.

---

## 📋 Table of Contents

- [Visual Studio Code](#visual-studio-code)
- [PyCharm Professional/Community](#pycharm-professionalcommunity)
- [Cursor](#cursor)
- [IntelliJ IDEA](#intellij-idea)
- [Sublime Text](#sublime-text)
- [Vim/Neovim](#vimneovim)

---

## Visual Studio Code

### Automatic Setup

The `setup-dev-env.ps1` script automatically creates `.vscode/settings.json` with the correct configuration.

### Manual Configuration

#### 1. Select Python Interpreter

1. Open Command Palette: `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (macOS)
2. Type: `Python: Select Interpreter`
3. Choose: `.venv-backend\Scripts\python.exe`

#### 2. Workspace Settings

Create or edit `.vscode/settings.json`:

```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/.venv-backend/Scripts/python.exe",
  "python.terminal.activateEnvironment": true,
  "python.testing.pytestEnabled": true,
  "python.testing.pytestArgs": [
    "backend/tests",
    "-v"
  ],
  "python.linting.enabled": true,
  "python.linting.pylintEnabled": false,
  "python.linting.flake8Enabled": true,
  "python.formatting.provider": "black",
  "editor.formatOnSave": true,
  "files.exclude": {
    "**/.venv-backend": true,
    "**/.venv-physics": true,
    "**/__pycache__": true,
    "**/.pytest_cache": true
  },
  "python.analysis.extraPaths": [
    "${workspaceFolder}/backend",
    "${workspaceFolder}/physics"
  ]
}
```

#### 3. Recommended Extensions

Install these extensions for the best experience:

- **Python** (`ms-python.python`) - Python language support
- **Pylance** (`ms-python.vscode-pylance`) - Fast Python language server
- **Python Debugger** (`ms-python.debugpy`) - Debugging support
- **ESLint** (`dbaeumer.vscode-eslint`) - JavaScript/TypeScript linting
- **Prettier** (`esbenp.prettier-vscode`) - Code formatting
- **Docker** (`ms-azuretools.vscode-docker`) - Docker support
- **GitLens** (`eamodio.gitlens`) - Enhanced Git integration

#### 4. Launch Configuration

Create `.vscode/launch.json` for debugging:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Backend API",
      "type": "debugpy",
      "request": "launch",
      "module": "uvicorn",
      "args": [
        "app.main:app",
        "--reload",
        "--host", "0.0.0.0",
        "--port", "8000"
      ],
      "cwd": "${workspaceFolder}/backend",
      "env": {
        "PYTHONPATH": "${workspaceFolder}/backend"
      },
      "console": "integratedTerminal"
    },
    {
      "name": "Physics Service",
      "type": "debugpy",
      "request": "launch",
      "module": "app.server",
      "cwd": "${workspaceFolder}/physics",
      "env": {
        "PYTHONPATH": "${workspaceFolder}/physics"
      },
      "console": "integratedTerminal"
    },
    {
      "name": "Backend Tests",
      "type": "debugpy",
      "request": "launch",
      "module": "pytest",
      "args": [
        "tests/",
        "-v"
      ],
      "cwd": "${workspaceFolder}/backend",
      "console": "integratedTerminal"
    }
  ]
}
```

#### 5. Tasks Configuration

Create `.vscode/tasks.json` for common tasks:

```json
{
  "version": "2.0.0",
  "tasks": [
    {
      "label": "Start Backend",
      "type": "shell",
      "command": "uvicorn app.main:app --reload",
      "options": {
        "cwd": "${workspaceFolder}/backend"
      },
      "problemMatcher": []
    },
    {
      "label": "Start Frontend",
      "type": "shell",
      "command": "npm run dev",
      "options": {
        "cwd": "${workspaceFolder}/frontend"
      },
      "problemMatcher": []
    },
    {
      "label": "Run Backend Tests",
      "type": "shell",
      "command": "pytest tests/ -v",
      "options": {
        "cwd": "${workspaceFolder}/backend"
      },
      "problemMatcher": []
    }
  ]
}
```

---

## PyCharm Professional/Community

### Automatic Detection

PyCharm automatically detects virtual environments in the project root.

### Manual Configuration

#### 1. Configure Python Interpreter

1. Go to: `File > Settings` (Windows/Linux) or `PyCharm > Preferences` (macOS)
2. Navigate to: `Project: axiom_max > Python Interpreter`
3. Click the gear icon ⚙️ → `Add...`
4. Select: `Existing environment`
5. Click the folder icon and browse to: `e:\AXIOM MAX\axiom_max\.venv-backend\Scripts\python.exe`
6. Click `OK`

#### 2. Mark Directories

1. Right-click on `backend` folder → `Mark Directory as > Sources Root`
2. Right-click on `backend/tests` folder → `Mark Directory as > Test Sources Root`
3. Right-click on `physics` folder → `Mark Directory as > Sources Root`

#### 3. Configure Run Configurations

**Backend API:**

1. Go to: `Run > Edit Configurations...`
2. Click `+` → `Python`
3. Configure:
   - **Name**: Backend API
   - **Script path**: Select `uvicorn` from `.venv-backend\Scripts\`
   - **Parameters**: `app.main:app --reload`
   - **Working directory**: `e:\AXIOM MAX\axiom_max\backend`
   - **Python interpreter**: `.venv-backend`
4. Click `OK`

**Physics Service:**

1. Click `+` → `Python`
2. Configure:
   - **Name**: Physics Service
   - **Module name**: `app.server`
   - **Working directory**: `e:\AXIOM MAX\axiom_max\physics`
   - **Python interpreter**: `.venv-physics`
3. Click `OK`

**Backend Tests:**

1. Click `+` → `pytest`
2. Configure:
   - **Name**: Backend Tests
   - **Target**: `Custom`
   - **Working directory**: `e:\AXIOM MAX\axiom_max\backend`
   - **Python interpreter**: `.venv-backend`
3. Click `OK`

#### 4. Enable Code Quality Tools

1. Go to: `File > Settings > Tools > Python Integrated Tools`
2. Set:
   - **Default test runner**: pytest
   - **Docstring format**: Google
3. Go to: `File > Settings > Editor > Inspections`
4. Enable: `Python > PEP 8 coding style violation`

---

## Cursor

Cursor uses the same configuration as VS Code. Follow the [Visual Studio Code](#visual-studio-code) instructions above.

**Additional Notes:**

- Cursor automatically detects `.vscode/settings.json`
- All VS Code extensions work in Cursor
- Use the same keyboard shortcuts as VS Code

---

## IntelliJ IDEA

### Configuration

#### 1. Add Python Plugin

1. Go to: `File > Settings > Plugins`
2. Search for: `Python`
3. Install the Python plugin
4. Restart IntelliJ IDEA

#### 2. Configure Python SDK

1. Go to: `File > Project Structure > Project`
2. Click `New...` under Project SDK
3. Select: `Python SDK`
4. Choose: `Existing environment`
5. Browse to: `e:\AXIOM MAX\axiom_max\.venv-backend\Scripts\python.exe`
6. Click `OK`

#### 3. Configure Modules

1. Go to: `File > Project Structure > Modules`
2. Mark `backend` as Sources
3. Mark `backend/tests` as Tests
4. Mark `physics` as Sources
5. Click `OK`

---

## Sublime Text

### Configuration

#### 1. Install Package Control

1. Open Command Palette: `Ctrl+Shift+P`
2. Type: `Install Package Control`
3. Press Enter

#### 2. Install Python Packages

1. Open Command Palette: `Ctrl+Shift+P`
2. Type: `Package Control: Install Package`
3. Install:
   - **Anaconda** (Python IDE features)
   - **SublimeLinter**
   - **SublimeLinter-flake8**

#### 3. Configure Python Interpreter

Create or edit `axiom_max.sublime-project`:

```json
{
  "folders": [
    {
      "path": "."
    }
  ],
  "settings": {
    "python_interpreter": "e:\\AXIOM MAX\\axiom_max\\.venv-backend\\Scripts\\python.exe",
    "anaconda_linting": true,
    "anaconda_linting_behaviour": "always",
    "pep8": true
  },
  "build_systems": [
    {
      "name": "Backend API",
      "cmd": ["uvicorn", "app.main:app", "--reload"],
      "working_dir": "${project_path}/backend",
      "env": {
        "PYTHONPATH": "${project_path}/backend"
      }
    }
  ]
}
```

---

## Vim/Neovim

### Configuration

#### 1. Install Plugin Manager

For Neovim, use `vim-plug`:

```vim
" Install vim-plug if not already installed
if empty(glob('~/.local/share/nvim/site/autoload/plug.vim'))
  silent !curl -fLo ~/.local/share/nvim/site/autoload/plug.vim --create-dirs
    \ https://raw.githubusercontent.com/junegunn/vim-plug/master/plug.vim
endif
```

#### 2. Install Python Plugins

Add to `~/.config/nvim/init.vim`:

```vim
call plug#begin()

" Python support
Plug 'neovim/nvim-lspconfig'
Plug 'hrsh7th/nvim-cmp'
Plug 'hrsh7th/cmp-nvim-lsp'
Plug 'nvim-treesitter/nvim-treesitter', {'do': ':TSUpdate'}

" File explorer
Plug 'preservim/nerdtree'

" Git integration
Plug 'tpope/vim-fugitive'

call plug#end()
```

#### 3. Configure Python LSP

Add to `~/.config/nvim/init.vim`:

```vim
lua << EOF
local nvim_lsp = require('lspconfig')

-- Python LSP
nvim_lsp.pyright.setup{
  cmd = {"e:/AXIOM MAX/axiom_max/.venv-backend/Scripts/pyright-langserver.exe", "--stdio"},
  settings = {
    python = {
      pythonPath = "e:/AXIOM MAX/axiom_max/.venv-backend/Scripts/python.exe",
      analysis = {
        autoSearchPaths = true,
        useLibraryCodeForTypes = true
      }
    }
  }
}
EOF
```

#### 4. Set Python Path

Add to `~/.config/nvim/init.vim`:

```vim
let g:python3_host_prog = 'e:/AXIOM MAX/axiom_max/.venv-backend/Scripts/python.exe'
```

---

## 🔄 Switching Between Environments

### For Backend Development

All IDEs should use: `.venv-backend\Scripts\python.exe`

### For Physics Development

Switch to: `.venv-physics\Scripts\python.exe`

**In VS Code:**

1. `Ctrl+Shift+P` → `Python: Select Interpreter`
2. Choose `.venv-physics\Scripts\python.exe`

**In PyCharm:**

1. `File > Settings > Project > Python Interpreter`
2. Select `.venv-physics` from dropdown

---

## 🧪 Testing IDE Configuration

### Verify IntelliSense

1. Open `backend/app/main.py`
2. Type `from fastapi import `
3. IntelliSense should show FastAPI imports

### Verify Debugging

1. Set a breakpoint in `backend/app/main.py`
2. Run the Backend API debug configuration
3. Breakpoint should be hit

### Verify Testing

1. Open `backend/tests/test_health.py`
2. Run tests using IDE test runner
3. Tests should pass

---

## 📚 Additional Resources

- [VS Code Python Tutorial](https://code.visualstudio.com/docs/python/python-tutorial)
- [PyCharm Quick Start Guide](https://www.jetbrains.com/help/pycharm/quick-start-guide.html)
- [Sublime Text Documentation](https://www.sublimetext.com/docs/)
- [Neovim Documentation](https://neovim.io/doc/)

---

## ❓ FAQ

**Q: Can I use different IDEs for different parts of the project?**

A: Yes! You can use PyCharm for backend, VS Code for frontend, and any other IDE simultaneously.

**Q: Will changes made in one IDE appear in another?**

A: Yes, all IDEs work on the same files. Changes are immediately visible across all IDEs.

**Q: Do I need to configure each IDE separately?**

A: Yes, but the virtual environments are shared. You only need to point each IDE to the same Python interpreter.

**Q: Can I use the terminal in my IDE?**

A: Yes, all IDEs have integrated terminals. They should automatically activate the virtual environment.

---

## ✅ Best Practices

1. **Use one IDE at a time** to avoid file locking issues
2. **Restart your IDE** after changing virtual environments
3. **Keep IDE configurations in version control** (`.vscode/`, `.idea/`)
4. **Use IDE-specific .gitignore** to exclude user-specific settings
5. **Update IDE plugins regularly** for best compatibility

---

Happy coding with your favorite IDE! 🚀
