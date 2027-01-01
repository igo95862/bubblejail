# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2019-2022 igo95862
from __future__ import annotations

from collections.abc import Iterator
from os import environ
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import BinaryIO

    Pathlike = str | Path


class SandboxConfigBase:
    __slots__ = ()
    arg_word: str

    def to_args(self) -> Iterator[str]:
        yield self.arg_word

    def get_sort_key(self) -> str | None:
        return None


class ShareNetwork(SandboxConfigBase):
    __slots__ = ()
    arg_word = "--share-net"


class FilesystemConfigBase(SandboxConfigBase):
    __slots__ = ("permissions", "dest")

    def __init__(self, dest: Pathlike, permissions: int | None = None):
        super().__init__()
        self.permissions = permissions
        self.dest = str(dest)

    def _to_permissions_args(self) -> Iterator[str]:
        if self.permissions is not None:
            yield "--perms"
            yield f"{self.permissions:04o}"

    def to_args(self) -> Iterator[str]:
        yield from self._to_permissions_args()
        yield self.arg_word
        yield self.dest

    def get_sort_key(self) -> str:
        return self.dest


class FilesystemMappingBase(FilesystemConfigBase):
    __slots__ = ("src",)

    def __init__(
        self,
        src: Pathlike,
        dest: Pathlike | None = None,
        permissions: int | None = None,
    ):
        super().__init__(dest=dest or src, permissions=permissions)
        self.src = str(src)

    def to_args(self) -> Iterator[str]:
        yield from self._to_permissions_args()
        yield self.arg_word
        yield self.src
        yield self.dest


class DirCreate(FilesystemConfigBase):
    __slots__ = ()
    arg_word = "--dir"


class Symlink(FilesystemMappingBase):
    __slots__ = ()
    arg_word = "--symlink"


class EnvironVar(SandboxConfigBase):
    __slots__ = ("var_name", "var_value")
    arg_word = "--setenv"

    def __init__(self, var_name: str, var_value: str | None = None):
        super().__init__()
        self.var_name = var_name
        self.var_value = var_value

    def to_args(self) -> Iterator[str]:
        yield from super().to_args()

        yield self.var_name
        yield (self.var_value if self.var_value is not None else environ[self.var_name])


class ReadOnlyBind(FilesystemMappingBase):
    __slots__ = ()
    arg_word = "--ro-bind"


class ReadOnlyBindTry(FilesystemMappingBase):
    __slots__ = ()
    arg_word = "--ro-bind-try"


class Bind(FilesystemMappingBase):
    __slots__ = ()
    arg_word = "--bind"


class BindTry(FilesystemMappingBase):
    __slots__ = ()
    arg_word = "--bind-try"


class DevBind(FilesystemMappingBase):
    __slots__ = ()
    arg_word = "--dev-bind"


class DevBindTry(ReadOnlyBind):
    __slots__ = ()
    arg_word = "--dev-bind-try"


class ChangeDir(SandboxConfigBase):
    __slots__ = ("dest",)
    arg_word = "--chdir"

    def __init__(self, dest: Pathlike):
        super().__init__()
        self.dest = str(dest)

    def to_args(self) -> Iterator[str]:
        yield from super().to_args()
        yield self.dest


class BwrapRawArgs(SandboxConfigBase):
    __slots__ = ("raw_args",)
    arg_word = ""

    def __init__(self, raw_args: list[str]):
        super().__init__()
        self.raw_args = raw_args

    def to_args(self) -> Iterator[str]:
        yield from self.raw_args


class FileTransfer(FilesystemConfigBase):
    __slots__ = ("content", "_temp_file")
    arg_word = "--ro-bind-data"

    def __init__(self, content: bytes, dest: Pathlike, permissions: int | None = None):
        super().__init__(dest, permissions)
        self.content = content
        self._temp_file: BinaryIO | None = None

    def get_temp_file(self) -> BinaryIO:
        if self._temp_file is not None:
            return self._temp_file

        from .utils import copy_data_to_temp_file

        new_tempfile = copy_data_to_temp_file(self.content)
        self._temp_file = new_tempfile
        return new_tempfile

    def to_args(self) -> Iterator[str]:
        yield from self._to_permissions_args()
        yield self.arg_word
        yield str(self.get_temp_file().fileno())
        yield self.dest


class DbusCommon:
    __slots__ = ("bus_name",)
    arg_word: str = "ERROR"

    def __init__(self, bus_name: str):
        self.bus_name = bus_name

    def to_args(self) -> str:
        return f"{self.arg_word}={self.bus_name}"


class DbusSessionArgs(DbusCommon):
    __slots__ = ()


class DbusSystemArgs(DbusCommon):
    __slots__ = ()


class DbusSessionTalkTo(DbusSessionArgs):
    __slots__ = ()
    arg_word = "--talk"


class DbusSessionOwn(DbusSessionArgs):
    __slots__ = ()
    arg_word = "--own"


class DbusSessionSee(DbusSessionArgs):
    __slots__ = ()
    arg_word = "--see"


class DbusSessionRule(DbusSessionArgs):
    __slots__ = ("interface_method", "object_path")

    def __init__(
        self,
        bus_name: str,
        interface_method: str = "*",
        object_path: str = "/*",
    ):
        super().__init__(bus_name)
        self.interface_method = interface_method
        self.object_path = object_path

    def to_args(self) -> str:
        return (
            f"{self.arg_word}={self.bus_name}="
            f"{self.interface_method}@{self.object_path}"
        )


class DbusSessionCall(DbusSessionRule):
    __slots__ = ()
    arg_word = "--call"


class DbusSessionBroadcast(DbusSessionRule):
    __slots__ = ()
    arg_word = "--broadcast"


class DbusSessionRawArg(DbusSessionArgs):
    __slots__ = ()

    def to_args(self) -> str:
        return self.bus_name


class DbusSystemRawArg(DbusSystemArgs):
    __slots__ = ()

    def to_args(self) -> str:
        return self.bus_name


class SeccompDirective:
    __slots__ = ()


class SeccompSyscallErrno(SeccompDirective):
    __slots__ = ("syscall_name", "errno", "skip_on_not_exists")

    def __init__(
        self,
        syscall_name: str,
        errno: int,
        skip_on_not_exists: bool = False,
    ):
        self.syscall_name = syscall_name
        self.errno = errno
        self.skip_on_not_exists = skip_on_not_exists


class LaunchArguments:
    __slots__ = ("launch_args", "priority")

    def __init__(
        self,
        launch_args: list[str],
        priority: int = 0,
    ) -> None:
        self.launch_args = launch_args
        self.priority = priority
