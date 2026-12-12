"""Comandos para respaldar la configuración: export e import."""
import shlex
import sys

from ..backup import BackupError, action_commands, export_settings, import_settings
from ..i18n import _
from ..menu import panel_plugin_base
from .usage import usage_error


def cmd_export(args):
    if len(args) != 1 or args[0].startswith("-"):
        return usage_error()
    try:
        export_settings(args[0], panel_plugin_base())
    except BackupError as e:
        print(e, file=sys.stderr)
        return 1
    print(_("Settings saved to {path}").format(path=args[0]))
    return 0


def cmd_import(args):
    if len(args) != 1 or args[0].startswith("-"):
        return usage_error()
    try:
        before, warnings = import_settings(args[0], panel_plugin_base())
    except BackupError as e:
        print(e, file=sys.stderr)
        return 1
    print(_("Settings imported from {path}").format(path=args[0]))
    print(_("To go back to the previous ones: {command}").format(
        command=f"xfspaces import {shlex.quote(before)}"))
    commands = action_commands()
    if commands:
        print(_("Its workspace actions run these commands:"))
        for command in commands:
            print(f"    {command}")
    for warning in warnings:
        print(warning, file=sys.stderr)
    return 0
