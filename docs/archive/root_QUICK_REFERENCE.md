# Quick Reference: Development Environment

## Setup (First Time)

```powershell
# Run setup script
.\setup-dev-env.ps1
```

## Daily Usage

```powershell
# Activate environment
.\activate-dev-env.ps1

# Start backend
cd backend
uvicorn app.main:app --reload

# Start physics (new terminal)
cd physics
python -m app.server

# Start frontend (new terminal)
cd frontend
npm run dev
```

## IDE Configuration

### VS Code
- Automatically configured by setup script
- Python interpreter: `.venv-backend\Scripts\python.exe`
- Press `F5` to debug

### PyCharm
1. `File > Settings > Project > Python Interpreter`
2. Select `.venv-backend\Scripts\python.exe`
3. Mark `backend` as Sources Root

### Cursor
- Same as VS Code (auto-configured)

## Common Commands

```powershell
# Run tests
cd backend
pytest tests/ -v

# Update dependencies
pip install --upgrade -r requirements.txt

# Deactivate environment
deactivate
```

## Troubleshooting

**Issue**: Scripts disabled
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Issue**: Module not found
```powershell
.\activate-dev-env.ps1
pip install -r backend\requirements.txt --force-reinstall
```

**Issue**: Port in use
```powershell
netstat -ano | findstr :8000
taskkill /PID <PID> /F
```

## Full Documentation

- [`DEV_ENVIRONMENT_SETUP.md`](DEV_ENVIRONMENT_SETUP.md) - Complete setup guide
- [`IDE_CONFIGURATION_GUIDE.md`](IDE_CONFIGURATION_GUIDE.md) - IDE-specific instructions
