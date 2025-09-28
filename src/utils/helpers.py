def format_time(seconds):
    """Convert seconds to a formatted string (HH:MM:SS)."""
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"

def parse_command(command):
    """Parse a command string into its components."""
    parts = command.split()
    cmd = parts[0] if parts else None
    args = parts[1:] if len(parts) > 1 else []
    return cmd, args