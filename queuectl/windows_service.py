import win32serviceutil
import win32service
import win32event
import servicemanager
import socket
import sys
import os
from .worker import Worker
from .storage import JobStorage
from .config import Config

class QueueCTLService(win32serviceutil.ServiceFramework):
    _svc_name_ = "QueueCTLService"
    _svc_display_name_ = "QueueCTL Background Workers"
    _svc_description_ = "Manages QueueCTL background worker processes"

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        socket.setdefaulttimeout(60)
        self.workers = []

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.stop_event)
        for worker in self.workers:
            if worker and worker.is_alive():
                worker.terminate()

    def SvcDoRun(self):
        import threading
        import time
        
        # Configure logging
        log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, 'queuectl_service.log')
        
        with open(log_file, 'a') as f:
            sys.stdout = f
            sys.stderr = f
            
            try:
                # Start workers
                self.workers = []
                storage = JobStorage()
                config = Config()
                
                # Start worker threads
                for i in range(2):  # Start 2 workers by default
                    worker = Worker(i + 1, storage, config, threading.Event())
                    worker.daemon = True
                    worker.start()
                    self.workers.append(worker)
                    print(f"Started worker {i+1}")
                
                # Keep service running
                win32event.WaitForSingleObject(self.stop_event, win32event.INFINITE)
                
            except Exception as e:
                print(f"Service error: {e}")
                raise

def install_service():
    """Install the service."""
    import win32serviceutil
    import win32api
    import win32con
    
    try:
        # Get the path to the Python interpreter and script
        python_exe = sys.executable
        script = os.path.abspath(__file__)
        
        # Install the service using the class-based approach
        win32serviceutil.HandleCommandLine(
            QueueCTLService,
            argv=['', '--startup=auto', 'install']
        )
        
        # Set the service description in the registry
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r'SYSTEM\CurrentControlSet\Services\QueueCTLService',
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.SetValueEx(
                key,
                'Description',
                0,
                winreg.REG_SZ,
                'Manages QueueCTL background worker processes'
            )
            winreg.CloseKey(key)
        except Exception as e:
            print(f"Warning: Could not set service description: {e}")
        
        print("\nService installed successfully!")
        print("Start the service with: net start QueueCTLService")
        return True
        
    except Exception as e:
        print(f"Error installing service: {e}")
        return False

def uninstall_service():
    """Uninstall the service."""
    try:
        # Stop the service first if it's running
        try:
            import win32serviceutil
            win32serviceutil.StopService('QueueCTLService')
        except Exception as e:
            print(f"Note: Could not stop service (may not be running): {e}")
            
        # Remove the service
        win32serviceutil.HandleCommandLine(
            QueueCTLService,
            argv=['', 'remove']
        )
        print("\nService uninstalled successfully!")
        return True
    except Exception as e:
        print(f"Error uninstalling service: {e}")
        return False

if __name__ == '__main__':
    import sys
    
    if len(sys.argv) == 1:
        # If no arguments, run as a service
        if os.name == 'nt':
            import servicemanager
            servicemanager.Initialize()
            servicemanager.PrepareToHostSingle(QueueCTLService)
            servicemanager.StartServiceCtrlDispatcher()
        else:
            print("This script is only for Windows services.")
            sys.exit(1)
    else:
        # Handle command line arguments
        if sys.argv[1] == 'install':
            if install_service():
                print("Service installed successfully.")
                print("Start the service with: net start QueueCTLService")
        elif sys.argv[1] == 'uninstall':
            print("Stopping service if running...")
            os.system('net stop QueueCTLService 2>nul')
            if uninstall_service():
                print("Service uninstalled successfully.")
        elif sys.argv[1] == 'start':
            os.system('net start QueueCTLService')
        elif sys.argv[1] == 'stop':
            os.system('net stop QueueCTLService')
        elif sys.argv[1] == 'restart':
            os.system('net stop QueueCTLService 2>nul')
            os.system('net start QueueCTLService')
        else:
            print("Usage:")
            print(f"  {sys.argv[0]} install   - Install the service")
            print(f"  {sys.argv[0]} uninstall - Uninstall the service")
            print(f"  {sys.argv[0]} start     - Start the service")
            print(f"  {sys.argv[0]} stop      - Stop the service")
            print(f"  {sys.argv[0]} restart   - Restart the service")
