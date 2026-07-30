import sys
import os
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow

def main():
    print(sys.argv)
    app = QApplication(sys.argv)

    image_path = None
    if len(sys.argv) > 1:
        # Recombine all parts just in case spaces broke them apart
        combined_path = " ".join(sys.argv[1:])
        
        # Clean off any literal or escaped quotes and trailing whitespace
        possible_path = combined_path.strip('"\' ')
        
        # Normalize the slashes for Windows
        absolute_path = os.path.abspath(possible_path)
        
        if os.path.exists(absolute_path):
            image_path = absolute_path
        else:
            # Backup check: Try reading just the first raw argument if joining failed
            first_arg = sys.argv[1].strip('"\' ')
            first_abs = os.path.abspath(first_arg)
            if os.path.exists(first_abs):
                image_path = first_abs

    window = MainWindow(image_path=image_path)
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
