"""Utility for UTF-8 encoding setup on Windows"""
import sys
import io


def setup_utf8_encoding():
    """Setup UTF-8 encoding for Windows console output - safe version"""
    if sys.platform == 'win32':
        try:
            if sys.stdout is None:
                sys.stdout = io.StringIO()
            if sys.stderr is None:
                sys.stderr = io.StringIO()

            # Check if stdout/stderr are already wrapped or closed
            if hasattr(sys.stdout, 'buffer') and not sys.stdout.closed:
                # Check if it's already a TextIOWrapper with UTF-8
                if not isinstance(sys.stdout, io.TextIOWrapper) or sys.stdout.encoding != 'utf-8':
                    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
            
            if hasattr(sys.stderr, 'buffer') and not sys.stderr.closed:
                if not isinstance(sys.stderr, io.TextIOWrapper) or sys.stderr.encoding != 'utf-8':
                    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)
            
            # Set console code page to UTF-8 if possible
            try:
                import os
                os.system('chcp 65001 >nul 2>&1')
            except:
                pass
        except (AttributeError, ValueError, OSError):
            # If stdout/stderr are closed or not available, skip
            pass

