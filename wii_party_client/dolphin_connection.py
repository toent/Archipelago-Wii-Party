from logging import Logger
from typing import Any
import Utils
import dolphin_memory_engine as dme
import asyncio
import psutil
from .memory_addresses import AddrInfo, AddrType

WP_GAME_VERSION = None

# Process names used by the common Dolphin builds and forks. Store names
# without the optional Windows .exe suffix so one list works on every OS.
STANDARD_DOLPHIN_PROCESS_NAMES = frozenset({
    "dolphin",
    "dolphinqt2",
    "dolphin-emu",
    "dolphin-emu-qt2",
    "dolphin-emu-wx",
})

FORK_DOLPHIN_PROCESS_NAMES = frozenset({
    "slippi dolphin",
    "slippi-dolphin",
    "slippi_dolphin",
    "dolphinmpn",
    "dolphin mpn",
    "dolphin-mpn",
    "primehack",
    "ishiiruka",
})

SUPPORTED_DOLPHIN_PROCESS_NAMES = STANDARD_DOLPHIN_PROCESS_NAMES | FORK_DOLPHIN_PROCESS_NAMES

class DolphinException(Exception):
    pass

class DolphinClient:
    def __init__(self, logger: Logger):
        self.dme = dme
        self.logger = logger
        self.attempt = 1
        self.told_region = False
        self.told_fork_warning = False
        self._last_region_msg = None


    @staticmethod
    def get_running_dolphin_processes() -> list[str]:
        """Return the names of running supported Dolphin processes."""
        running_processes = []

        # Iterate through all running processes across the OS
        for proc in psutil.process_iter(['name']):
            try:
                process_name = proc.info['name']
                if process_name is None:
                    continue

                # Windows adds .exe; normalise it and compare case-insensitively
                # so the same aliases work on Windows, macOS, and Linux.
                normalised_name = process_name.casefold().removesuffix(".exe")
                if normalised_name in SUPPORTED_DOLPHIN_PROCESS_NAMES:
                    running_processes.append(process_name)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        return running_processes

    @classmethod
    def check_for_dolphin(cls) -> int:
        dolphin_count = len(cls.get_running_dolphin_processes())

        if dolphin_count > 1:
            return 2
        elif dolphin_count == 1:
            return 1
        else:
            return 0

    async def attempt_to_hook(self):
        fork_processes = [
            process_name
            for process_name in self.get_running_dolphin_processes()
            if process_name.casefold().removesuffix(".exe") in FORK_DOLPHIN_PROCESS_NAMES
        ]
        if fork_processes and not self.told_fork_warning:
            self.logger.warning(
                "Detected Dolphin fork: %s. Wii Party AP is developed and tested with standard Dolphin, "
                "memory addresses or client behaviour may not work correctly. Please report back if things work or don't.",
                ", ".join(fork_processes),
            )
            self.told_fork_warning = True

        if not self.dme.is_hooked():
            self.logger.info(f"Attempting to hook: Attempt {self.attempt}")
            self.dme.hook()

        if self.dme.is_hooked():
            self.logger.info("Hooked successfully!")
            self.attempt = 1  # Reset counter on success
        else:
            dolphin_status = self.check_for_dolphin()

            if dolphin_status == 0:
                self.logger.info("Failed to hook! Dolphin isn't running!")
            elif dolphin_status == 1:
                self.logger.info("Failed to hook! Wii Party isn't running!")
            elif dolphin_status == 2:
                self.logger.info("Failed to hook! Too many Dolphin instances are running!")

            self.attempt += 1
            await asyncio.sleep(5)

    def _log_region(self, message: str):
        """Logs a region message only when it differs from the last one, as check_region can run every loop"""
        if message != self._last_region_msg:
            self.logger.info(message)
            self._last_region_msg = message

    def check_region(self):
        global WP_GAME_VERSION

        try:
            byte = self.dme.read_bytes(0x80000000, 6)
            decoded = byte.decode("utf-8", errors="ignore")
        except RuntimeError:
            self._log_region("Waiting for memory to initialise...")
            return False

        if decoded == "SUPP01":
            detected_version = "PAL"
        elif decoded == "SUPE01":
            detected_version = "NTSC-U"
        else:
            WP_GAME_VERSION = None
            self.told_region = False
            self._log_region(f"Unsupported or unreadable game ID: {decoded!r}")
            return False

        if WP_GAME_VERSION != detected_version:
            self.told_region = False

        WP_GAME_VERSION = detected_version
        if not self.told_region:
            self.logger.info(f"{detected_version} Detected!")
            self.told_region = True

        return True

    def is_hooked(self):
        if self.dme.is_hooked():
            return True
        else:
            return False

    def _assert_hooked(self):
        if not self.dme.is_hooked():
            raise DolphinException("Not hooked to Dolphin")

    def disconnect(self):
        global WP_GAME_VERSION

        if self.dme.is_hooked():
            self.dme.un_hook()

        WP_GAME_VERSION = None
        self.told_region = False
        self.told_fork_warning = False
        self._last_region_msg = None

    def _resolve_addr(self, address: AddrInfo | int) -> int:
        """Resolves an AddrInfo, including chained AddrInfos and their pointers, to a real address.
        A plain int is returned as is. Not cached, as pointers move between scenes"""

        self._assert_hooked()

        if isinstance(address, int):
            return address

        chain: list[AddrInfo] = []
        curr: AddrInfo | int = address

        while isinstance(curr, AddrInfo):
            chain.append(curr)
            curr = curr.addr

        if not isinstance(curr, int):
            raise TypeError(f"Expected int or AddrInfo for addr, got {type(curr).__name__}")

        # The innermost AddrInfo is the base, so its pointers come first
        offsets: list[int] = []
        for node in reversed(chain):
            if node.pointers:
                offsets.extend(node.pointers)

        if offsets:
            return self.dme.follow_pointers(curr, offsets)

        return curr

    # Every read/write below takes either a plain int address or an AddrInfo

    def read_byte(self, address: AddrInfo | int) -> int:
        return self.dme.read_byte(self._resolve_addr(address))

    def read_bytes(self, address: AddrInfo | int, size: int) -> bytes:
        return self.dme.read_bytes(self._resolve_addr(address), size)

    def read_word(self, address: AddrInfo | int) -> int:
        return self.dme.read_word(self._resolve_addr(address))

    def read_float(self, address: AddrInfo | int) -> float:
        return self.dme.read_float(self._resolve_addr(address))

    def read_string(self, address: AddrInfo | int, length: int = 32) -> str:
        data = self.dme.read_bytes(self._resolve_addr(address), length)
        return data.decode("utf-8", errors="ignore").split("\x00", 1)[0]

    def write_byte(self, address: AddrInfo | int, value: int):
        self.dme.write_byte(self._resolve_addr(address), int(value))

    def write_bytes(self, address: AddrInfo | int, value: bytes):
        self.dme.write_bytes(self._resolve_addr(address), value)

    def write_word(self, address: AddrInfo | int, value: int):
        self.dme.write_word(self._resolve_addr(address), int(value))

    def write_float(self, address: AddrInfo | int, value: float):
        self.dme.write_float(self._resolve_addr(address), float(value))

    def follow_pointers(self, address: int, offsets: list[int]) -> int:
        self._assert_hooked()
        return self.dme.follow_pointers(address, offsets)

    def read(self, address: AddrInfo) -> Any:
        """Reads an AddrInfo using the type it was declared with"""

        match address.type:
            case AddrType.BYTE: return self.read_byte(address)
            case AddrType.HALFWORD: return int.from_bytes(self.read_bytes(address, 2), byteorder="big")
            case AddrType.WORD: return self.read_word(address)
            case AddrType.FLOAT: return self.read_float(address)
            case AddrType.STRING:
                if address.length <= 0:
                    raise ValueError("AddrInfo with type STRING needs a length")
                return self.read_string(address, address.length)
            case _: raise ValueError(f"AddrInfo.type={address.type} doesn't exist inside the class!")

    def write(self, address: AddrInfo, value: Any):
        """Writes to an AddrInfo using the type it was declared with"""

        match address.type:
            case AddrType.BYTE: self.write_byte(address, value)
            case AddrType.HALFWORD: self.write_bytes(address, int(value).to_bytes(2, byteorder="big"))
            case AddrType.WORD: self.write_word(address, value)
            case AddrType.FLOAT: self.write_float(address, value)
            case AddrType.STRING: self.write_bytes(address, value.encode("utf-8"))
            case _: raise ValueError(f"AddrInfo.type={address.type} doesn't exist inside the class!")