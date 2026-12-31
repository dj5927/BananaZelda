/* Generated into the pinned HUD translation unit so the engine's private
 * original item-box renderer and ownership test remain authoritative. */
uint8 NativeHudEquip(uint8 item, uint8 expected) {
  // Old inventory layout: 1..20 are Y slots; old bottle selection requires
  // a separate bottle cursor workflow and is intentionally not a touch slot.
  static const uint8 max_value[21] = {0,4,2,1,99,2,1,1,1,1,1,1,1,3,1,1,0,1,1,1,3};
  if (item == 0 || item >= 21 || item == kHudItem_BottleOld)
    return 5; // invalid
  if ((main_module_index != 7 && main_module_index != 9 && main_module_index != 11) || submodule_index != 0 ||
      flag_custom_spell_anim_active || flag_is_link_immobilized || flag_block_link_menu ||
      (main_module_index != 7 && trigger_special_entrance) || link_player_handler_state != 0 ||
      link_auxiliary_state || is_standing_in_doorway || (button_mask_b_y & 0x40) ||
      link_item_in_hand || link_state_bits || link_grabbing_wall || link_unk_master_sword)
    return 3; // busy, title, transition, menu or active item use
  uint8 value = (&link_item_bow)[item - 1];
  if (!Hud_DoWeHaveThisItem(item) || value > max_value[item] || (item == 20 && value < 2))
    return 2; // unavailable/invalid inventory, do not modify anything
  if (value != expected)
    return 4; // touch was based on a stale inventory snapshot
  if (hud_cur_item != item) {
    hud_cur_item = item;
    sound_effect_2 = 32;
    Hud_UpdateEquippedItem();
    Hud_UpdateItemBox();
    flag_update_hud_in_nmi++;
  }
  return 1;
}