"""
demo_filesystem.py - Interactive File System Shell

A mini shell that exposes the FileSystem API as familiar Unix commands:

    ls [path]           - list directory
    cd <path>           - change directory
    mkdir <path>        - create directory
    rmdir <path>        - remove empty directory
    touch <path>        - create empty file
    echo <text> > <f>   - write text to file
    cat <path>          - print file contents
    rm <path>           - remove file
    stat <path>         - show inode info
    df                  - disk free space
    pwd                 - print working directory
    tree [path]         - tree listing
    debug               - show inode table and block bitmap
    help                - show available commands
    exit / quit         - leave the shell

Usage:
    python -m src.filesystem_simulator.demo_filesystem
"""

import sys
import os
import shlex

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.filesystem_simulator.filesystem import FileSystem

# Try to use rich for coloured output
try:
    from rich.console import Console
    console = Console()
    def cprint(*args, **kwargs):
        console.print(*args, **kwargs)
except ImportError:
    def cprint(*args, **kwargs):
        style = kwargs.pop("style", None)
        print(*args, **kwargs)


def print_help():
    cprint("\n[bold]Available commands:[/bold]" if True else "\nAvailable commands:")
    cmds = [
        ("ls [path]",          "List directory contents"),
        ("cd <path>",          "Change directory"),
        ("mkdir <path>",       "Create a directory"),
        ("rmdir <path>",       "Remove an empty directory"),
        ("touch <path>",       "Create an empty file"),
        ('echo <text> > <f>',  "Write text to a file"),
        ("cat <path>",         "Print file contents"),
        ("rm <path>",          "Remove a file"),
        ("stat <path>",        "Show inode metadata"),
        ("df",                 "Show disk usage"),
        ("pwd",                "Print working directory"),
        ("tree [path]",        "Tree-formatted listing"),
        ("debug",              "Show inode table and block bitmap"),
        ("help",               "Show this message"),
        ("exit / quit",        "Exit the shell"),
    ]
    for cmd, desc in cmds:
        cprint(f"  {cmd:<22} {desc}")
    print()


def run_shell():
    fs = FileSystem(num_blocks=64, max_inodes=128)
    fs.mount()
    cprint("[bold green]SimpleFS shell started.[/bold green] Type 'help' for commands.\n",
           style="bold green")

    while True:
        try:
            cwd = fs.pwd()
            prompt = f"simplefs:{cwd}$ "
            line = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not line:
            continue

        # Parse echo "text" > file
        if ">" in line and line.strip().startswith("echo"):
            parts = line.split(">", 1)
            text_part = parts[0].strip()[5:].strip()  # after "echo "
            file_part = parts[1].strip()
            # Remove surrounding quotes
            if (text_part.startswith('"') and text_part.endswith('"')) or \
               (text_part.startswith("'") and text_part.endswith("'")):
                text_part = text_part[1:-1]
            try:
                fs.echo(file_part, text_part)
                cprint(f"  Wrote {len(text_part)} bytes to {file_part}")
            except Exception as e:
                cprint(f"  Error: {e}", style="red")
            continue

        try:
            tokens = shlex.split(line)
        except ValueError:
            tokens = line.split()

        cmd = tokens[0].lower()
        args = tokens[1:]

        try:
            if cmd in ("exit", "quit"):
                cprint("Bye!")
                break

            elif cmd == "help":
                print_help()

            elif cmd == "pwd":
                cprint(f"  {fs.pwd()}")

            elif cmd == "ls":
                path = args[0] if args else "."
                entries = fs.ls(path)
                if entries:
                    for e in entries:
                        cprint(f"  {e}")
                else:
                    cprint("  (empty)")

            elif cmd == "cd":
                if not args:
                    cprint("  Usage: cd <path>", style="yellow")
                else:
                    fs.cd(args[0])

            elif cmd == "mkdir":
                if not args:
                    cprint("  Usage: mkdir <path>", style="yellow")
                else:
                    fs.mkdir(args[0])
                    cprint(f"  Created directory: {args[0]}")

            elif cmd == "rmdir":
                if not args:
                    cprint("  Usage: rmdir <path>", style="yellow")
                else:
                    fs.rmdir(args[0])
                    cprint(f"  Removed directory: {args[0]}")

            elif cmd == "touch":
                if not args:
                    cprint("  Usage: touch <path>", style="yellow")
                else:
                    fs.touch(args[0])
                    cprint(f"  Created file: {args[0]}")

            elif cmd == "cat":
                if not args:
                    cprint("  Usage: cat <path>", style="yellow")
                else:
                    content = fs.cat(args[0])
                    cprint(f"  {content}")

            elif cmd == "rm":
                if not args:
                    cprint("  Usage: rm <path>", style="yellow")
                else:
                    fs.rm(args[0])
                    cprint(f"  Removed: {args[0]}")

            elif cmd == "stat":
                if not args:
                    cprint("  Usage: stat <path>", style="yellow")
                else:
                    info = fs.stat(args[0])
                    for k, v in info.items():
                        cprint(f"  {k:<12}: {v}")

            elif cmd == "df":
                info = fs.df()
                for k, v in info.items():
                    cprint(f"  {k:<16}: {v}")

            elif cmd == "tree":
                path = args[0] if args else "/"
                lines = fs.tree(path)
                for l in lines:
                    cprint(f"  {l}")

            elif cmd == "debug":
                cprint("\n  [bold]Inode Table:[/bold]")
                for ino, inode in fs.inode_table.table.items():
                    cprint(f"    {inode}")
                cprint(f"\n  [bold]Block Bitmap:[/bold]")
                bitmap = fs.disk.bitmap_string()
                cprint(f"    {bitmap}")
                cprint(f"    (# = used, . = free, {len(bitmap)} blocks)\n")

            else:
                cprint(f"  Unknown command: '{cmd}'. Type 'help'.", style="yellow")

        except Exception as e:
            cprint(f"  Error: {e}", style="red")

    fs.unmount()


if __name__ == "__main__":
    run_shell()
