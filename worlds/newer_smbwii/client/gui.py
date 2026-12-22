"""Setup controls embedded in Archipelago's normal client window."""
import asyncio
import logging

from kvui import GameManager, MDBoxLayout, MDLabel, MDButton, MDButtonText, dp
from Utils import open_filename
from kivy.uix.checkbox import CheckBox
from kivy.clock import Clock


class NewerManager(GameManager):
    base_title = "Newer Super Mario Bros. Wii Client (Prototype)"

    def build(self):
        root = super().build()
        panel = MDBoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        self.setup_labels = {}
        entries = (
            ("patch", "Seed Patch", [("Newer AP seed", (".apnewersmbw",))]),
            ("game", "Original Game", [("Wii game / extracted main.dol", (".iso", ".rvz", ".wbfs", ".wia", ".dol"))]),
            ("newer_zip", "Newer v1.30 ZIP", [("Newer mod archive", (".zip",))]),
            ("dolphin", "Dolphin", [("Dolphin executable", (".exe", ""))]),
        )
        for field, title, filters in entries:
            row = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))
            button = MDButton(MDButtonText(text=title), style="outlined", size_hint_x=None, width=dp(175))
            button.bind(on_release=lambda _button, key=field, caption=title, types=filters: self.select_file(key, caption, types))
            label = MDLabel(text="Not selected", shorten=True, shorten_from="left")
            self.setup_labels[field] = label
            row.add_widget(button)
            row.add_widget(label)
            panel.add_widget(row)
        actions = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48), spacing=dp(8))
        for caption, callback in (
                ("Prepare Seed", lambda: asyncio.create_task(self.ctx.prepare_installation())),
                ("Prepare & Start Dolphin", lambda: asyncio.create_task(self.ctx.prepare_installation(start=True))),
                ("Start Dolphin", self.ctx.start_dolphin)):
            button = MDButton(MDButtonText(text=caption), style="filled")
            button.bind(on_release=lambda _button, action=callback: action())
            actions.add_widget(button)
        panel.add_widget(actions)
        auto_row = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36))
        auto = CheckBox(active=bool(self.ctx.setup.get("auto_start")), size_hint_x=None, width=dp(42))
        def remember_auto(_checkbox, active):
            self.ctx.setup["auto_start"] = active
            self.ctx.save_setup()
        auto.bind(active=remember_auto)
        auto_row.add_widget(auto)
        auto_row.add_widget(MDLabel(text="Automatically start Dolphin when opening a seed patch"))
        panel.add_widget(auto_row)
        self.setup_status = MDLabel(text="", valign="top")
        panel.add_widget(self.setup_status)
        self.setup_tab = self.add_client_tab("Newer Setup", panel)
        Clock.schedule_once(lambda _time: self.setup_tab.dispatch("on_release"), 0)
        self.refresh_setup()
        return root

    def select_file(self, field, title, filters):
        try:
            if self.ctx.preparing:
                raise ValueError("Wait for the current preparation to finish before changing files.")
            path = open_filename(title, filters)
            if not path:
                return
            if field == "patch":
                self.ctx.set_patch(path)
            else:
                self.ctx.setup[field] = path
                if field in ("game", "newer_zip"):
                    self.ctx.installation = self.ctx.memory = self.ctx.journal = None
                self.ctx.save_setup()
            self.refresh_setup()
        except Exception as error:
            logging.getLogger("Client").error("File selection failed: %s", error)

    def refresh_setup(self):
        for field, label in getattr(self, "setup_labels", {}).items():
            value = self.ctx.setup.get(field)
            if field == "newer_zip" and self.ctx.setup.get("resources"):
                value = "Cached Newer v1.30 resources" + (f" ({value})" if value else "")
            label.text = str(value or "Not selected")
        if hasattr(self, "setup_status"):
            self.setup_status.text = (self.ctx.game_status + "\n\nUse save slot 1. Collect Palm Beach Star Coins, "
                                      "PAL revision 2 sends pickups immediately; other versions confirm them on map return. "
                                      "Received Extra Life items apply on the map. "
                                      "No gameplay logic or shuffles; native Dolphin validation is still required.")
