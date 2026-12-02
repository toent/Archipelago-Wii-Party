"""
Memory Addresses for Wii Party (Known to be the same between PAL & NTSC-U)
"""


from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

class AddrType(Enum):
    """This dictates how an address should be read/wrote to by the read/write functions"""

    BYTE = 1
    HALFWORD = 2
    WORD = 3
    FLOAT = 4
    STRING = 5

@dataclass(frozen=True)
class AddrInfo:
    addr: int | AddrInfo
    type: AddrType
    pointers: list[int] | None = None


class Pointers:
    """Pointers for any address"""
    paused = [0x08, 0x10, 0x1D]

    class BGI:
        """Pointers for Board Game Island"""
        generic_data = [0x10, 0x18, 0x00, 0x14, 0x98]  # Anything inside this will have GD in the comment

        current_turn = [0x1CC]  # GD
        player_in_turn_1 = [0x1D0]  # GD
        player_in_turn_2 = [0x1D4]  # GD
        player_in_turn_3 = [0x1D8]  # GD
        player_in_turn_4 = [0x1DC]  # GD

        p1_to_goal = [0x1F4]  # GD
        p2_to_goal = [0x1F8]  # GD
        p3_to_goal = [0x1FC]  # GD
        p4_to_goal = [0x200]  # GD

        def get_player_start_space_part(self, player_num: int) -> list[int]: #GD
            """fetches the pointer to the tile object of the player in memory"""
            return [0x1C0, 0x00 + (player_num - 1) * 4, 0x2E8]

        def get_player_space_tag(self, player_num: int, tag_num: int) -> list[int]: #GD
            """fetches the pointer to the tag of the player's current tile in memory"""
            return self.get_player_start_space_part(player_num) + [0x00, 0x00 + (tag_num - 1) * 0x04, 0x18]

        def get_player_space_attr(self, player_num: int, attr_num: int) -> list[int]: #GD
            """fetches the pointer to the attribute of the player's current tile in memory"""
            return self.get_player_start_space_part(player_num) + [0xB8, 0x00 + (attr_num - 1) * 0x04]



class GameAddresses:
    """Addresses to do with anything in-game"""

    current_rel         = AddrInfo(0x803388A3, AddrType.BYTE)
    mini_in_results     = AddrInfo(0x935DDF4E, AddrType.HALFWORD)
    pg_in_results       = AddrInfo(0x935DFC0A, AddrType.HALFWORD)
    fp_minigame_submode = AddrInfo(0x80231B48, AddrType.WORD)  # Only works on the free-play selection
    game_mode           = AddrInfo(0x80231B40, AddrType.WORD)
    minigame_id         = AddrInfo(0x80235D8C, AddrType.WORD)

    game_diff           = AddrInfo(0x80231D75, AddrType.BYTE)

    paused              = AddrInfo(0x80246D18, AddrType.WORD, pointers=Pointers.paused)

class MenuAddresses:
    """Addresses to do with the menu"""
    pass

class PlayerAddresses:
    """Addresses to do with the player"""

    minigame_placement = AddrInfo(0x802319AB, AddrType.BYTE)  # If 4 player minigame type, 0 = 1st, else 1 = Win

class CPUAddresses:
    """Addresses to do with the active CPUs"""

    current_skill = AddrInfo(0x80231D78, AddrType.BYTE)  # For all CPUs | 0 = Beginner

class UnlockAddresses:
    """Addresses to do with in-game unlocks"""

    button_unlock  = AddrInfo(0x80337EA0, AddrType.WORD)  # Uses custom code by Dorian, see handle_button_unlocks in WPContext.py
    cpu_skill      = AddrInfo(0x802421EE, AddrType.BYTE)  # 1 = Expert, 2 = Master
    balance_boat_1 = AddrInfo(0x80242214, AddrType.BYTE)  # 1 = Double Up Intermediate, 2 = DU Expert, 3 = Time Attack
    balance_boat_2 = AddrInfo(0x80242215, AddrType.BYTE)  # Time Attack Unlocks: 1 = Intermediate, 2 = Expert
    rule_reversal  = AddrInfo(0x80242220, AddrType.BYTE)  # 0 = Locked, 1 = Unlocked | This will be 1 as the button unlock will handle this
    solo_mode      = AddrInfo(0x80242225, AddrType.BYTE)  # 1 = Intermediate, 2 = Expert

class BGIAddresses:
    """Addresses to do with Board Game Island"""

    generic_data = AddrInfo(0x80246810, AddrType.WORD, Pointers.BGI.generic_data)
    current_turn = AddrInfo(generic_data, AddrType.WORD, Pointers.BGI.current_turn)

    p1_to_goal = AddrInfo(generic_data, AddrType.WORD, Pointers.BGI.p1_to_goal)
    p2_to_goal = AddrInfo(generic_data, AddrType.WORD, Pointers.BGI.p2_to_goal)
    p3_to_goal = AddrInfo(generic_data, AddrType.WORD, Pointers.BGI.p3_to_goal)
    p4_to_goal = AddrInfo(generic_data, AddrType.WORD, Pointers.BGI.p4_to_goal)

    def get_player_steps_left_in_turn(self, player_num: int) -> AddrInfo:
        """fetches the address of the steps left in turn for a player"""
        return AddrInfo(self.generic_data, AddrType.WORD, Pointers.BGI.get_player_start_space_part(player_num) + [0x300])

    def get_player_space_type(self, player_num: int) -> AddrInfo:
        """fetches the address of the space type for a player"""
        return AddrInfo(self.generic_data, AddrType.WORD, Pointers.BGI.get_player_start_space_part(player_num) + [0x40])

    def get_player_space_tag_count(self, player_num: int) -> AddrInfo:
        """fetches the address of the space tag count for a player"""
        return AddrInfo(self.generic_data, AddrType.WORD, Pointers.BGI.get_player_start_space_part(player_num) + [0xB4])
    
    def get_player_space_tag(self, player_num: int, tag_num: int) -> AddrInfo:
        """fetches the address of the space tag for a player"""
        return AddrInfo(self.generic_data, AddrType.WORD, Pointers.BGI.get_player_space_tag(player_num, tag_num))

    def get_player_space_attr_count(self, player_num: int) -> AddrInfo:
        """fetches the address of the space attribute count for a player"""
        return AddrInfo(self.generic_data, AddrType.WORD, Pointers.BGI.get_player_start_space_part(player_num) + [0xBC])

    def get_player_space_attr(self, player_num: int, attr_num: int) -> AddrInfo:
        """fetches the address of the space attribute for a player"""
        return AddrInfo(self.generic_data, AddrType.WORD, Pointers.BGI.get_player_space_attr(player_num, attr_num))

    