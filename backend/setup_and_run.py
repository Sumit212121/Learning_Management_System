"""
One-time setup script:
1. Clears __pycache__ folders
2. Removes old migrations (keeps __init__.py)
3. Deletes old db.sqlite3
4. Runs makemigrations + migrate
5. Starts the Django dev server on port 8000
"""
import os
import sys
import shutil
import glob
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# 1. Clear all __pycache__ directories
print("=" * 50)
print("Step 1: Clearing all __pycache__ folders...")
for root, dirs, files in os.walk(BASE_DIR):
    # Skip venv and node_modules
    if 'venv' in root or 'node_modules' in root:
        continue
    for d in dirs:
        if d == '__pycache__':
            path = os.path.join(root, d)
            shutil.rmtree(path)
            print(f"  Deleted: {path}")
print("  Done!\n")

# 2. Remove old migration files (keep __init__.py)
print("Step 2: Removing old migration files...")
migrations_dir = os.path.join(BASE_DIR, 'api', 'migrations')
if os.path.exists(migrations_dir):
    for f in os.listdir(migrations_dir):
        fpath = os.path.join(migrations_dir, f)
        if f == '__init__.py' or os.path.isdir(fpath):
            if os.path.isdir(fpath) and f == '__pycache__':
                shutil.rmtree(fpath)
                print(f"  Deleted: {fpath}")
            continue
        os.remove(fpath)
        print(f"  Deleted: {fpath}")
print("  Done!\n")

# 3. Delete old database
print("Step 3: Deleting old db.sqlite3...")
db_path = os.path.join(BASE_DIR, 'db.sqlite3')
if os.path.exists(db_path):
    os.remove(db_path)
    print(f"  Deleted: {db_path}")
else:
    print("  No old database found.")
print("  Done!\n")

# 4. Run makemigrations
print("Step 4: Running makemigrations...")
python_exe = sys.executable
result = subprocess.run([python_exe, 'manage.py', 'makemigrations', 'api'], 
                       capture_output=True, text=True, cwd=BASE_DIR)
print(result.stdout)
if result.stderr:
    print(result.stderr)
print()

# 5. Run migrate
print("Step 5: Running migrate...")
result = subprocess.run([python_exe, 'manage.py', 'migrate'], 
                       capture_output=True, text=True, cwd=BASE_DIR)
print(result.stdout)
if result.stderr:
    print(result.stderr)
print()

print("=" * 50)
print("Setup complete! Starting Django server on port 8000...")
print("=" * 50)

# 6. Start the server
os.execvp(python_exe, [python_exe, 'manage.py', 'runserver', '0.0.0.0:8000'])
