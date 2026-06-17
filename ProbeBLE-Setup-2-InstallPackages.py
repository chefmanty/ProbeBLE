import sys
import subprocess
import importlib.util

def InstallPackage(name: str):
    if not importlib.util.find_spec(name):
        try:
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', name, '--config-settings', '--confirm-license=yes'])
        except subprocess.CalledProcessError as e:
            print(f"Err installing {name}: {e}")
            return False
    return True

subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'])
InstallPackage('simplepyble')
InstallPackage('PyQt5')
InstallPackage('pyqtgraph')
InstallPackage('bleak')
InstallPackage('pyserial')
