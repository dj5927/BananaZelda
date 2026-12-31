/* Generated into the pinned HUD translation unit so the engine's private
 * original item-box renderer and ownership test remain authoritative. */
uint8 NativeHudEquip(uint8 item, uint8 expected) {
  // Old inventory layout: 1..20 are Y slots; old bottle selection requires
  // a separate bottle cursor workflow and is intentionally not a touch slot.
  static const uint8 max_value[21] = {0,4,2,1,99,2,1,1,1,1,1,1,1,3,1,1,0,1,1,1,3};
  if (item == 0 || item >= 21 || item == kHudItem_BottleOld)
    return 5; // invalid
  bool inventory_menu = main_module_index == 14 && submodule_index == 1 &&
      (saved_module_for_menu == 7 || saved_module_for_menu == 9 || saved_module_for_menu == 11) &&
      overworld_map_state == 4;
  // Match the original gameplay item-switch routing. Only active Y item
  // use needs extra protection (the engine's player handler owns it).
  bool gameplay = (main_module_index == 7 || main_module_index == 9 || main_module_index == 11) &&
      submodule_index == 0 && !(flag_custom_spell_anim_active | flag_is_link_immobilized | flag_block_link_menu) &&
      (main_module_index == 7 || !trigger_special_entrance) &&
      !(button_mask_b_y & 0x40) && !link_item_in_hand;
  if (!gameplay && !inventory_menu)
    return 3; // title, transition, other menu or active item use
  uint8 value = (&link_item_bow)[item - 1];
  if (!Hud_DoWeHaveThisItem(item) || value > max_value[item] || (item == 20 && value < 2))
    return 2; // unavailable/invalid inventory, do not modify anything
  if (value != expected)
    return 4; // touch was based on a stale inventory snapshot
  if (hud_cur_item != item) {
    hud_cur_item = item;
    sound_effect_2 = 32;
    Hud_UpdateEquippedItem();
    if (inventory_menu) {
      // Hud_NormalMenu redraws the item grid and selected name this frame.
      timer_for_flashing_circle = 16;
    } else {
      Hud_UpdateItemBox();
      flag_update_hud_in_nmi++;
    }
  }
  return 1;
}