#!/usr/bin/env python3
"""Decode a Linux capability mask (hex) into capability names.
Usage: python3 capdecode.py 00000000a80425fb [more masks ...]"""
import sys

CAPS = ["CHOWN","DAC_OVERRIDE","DAC_READ_SEARCH","FOWNER","FSETID","KILL","SETGID","SETUID","SETPCAP",
"LINUX_IMMUTABLE","NET_BIND_SERVICE","NET_BROADCAST","NET_ADMIN","NET_RAW","IPC_LOCK","IPC_OWNER","SYS_MODULE",
"SYS_RAWIO","SYS_CHROOT","SYS_PTRACE","SYS_PACCT","SYS_ADMIN","SYS_BOOT","SYS_NICE","SYS_RESOURCE","SYS_TIME",
"SYS_TTY_CONFIG","MKNOD","LEASE","AUDIT_WRITE","AUDIT_CONTROL","SETFCAP","MAC_OVERRIDE","MAC_ADMIN","SYSLOG",
"WAKE_ALARM","BLOCK_SUSPEND","AUDIT_READ","PERFMON","BPF","CHECKPOINT_RESTORE"]

for arg in sys.argv[1:]:
    mask = int(arg, 16)
    names = [n for i, n in enumerate(CAPS) if (mask >> i) & 1]
    print("%s: %d capabilities" % (arg, len(names)))
    print("  " + (", ".join(names) if names else "(none)"))
    if mask >> len(CAPS):
        print("  bits beyond this list: 0x%x (capabilities newer than this script)" % (mask >> len(CAPS)))
