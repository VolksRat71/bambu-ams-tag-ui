# AMS Tag Writer

Put RFID tags on third-party filament spools so a Bambu Lab AMS recognizes the filament type and color.

## [Open the step-by-step guide](https://volksrat71.github.io/bambu-ams-tag-ui/)

[![A spool with the chip position marked 16 mm from the hole](docs/preview.png)](https://volksrat71.github.io/bambu-ams-tag-ui/)

It covers what to buy, matches your filament to the closest Bambu color (from a photo if you like), and shows where each chip goes. The app in this repo does the rest on your own computer: it writes the chips and checks that the AMS reads them.

## Install (Mac only for now)

You need [Homebrew](https://brew.sh), a Proxmark3 Easy with Iceman firmware, and 25 mm MIFARE Classic 1K **CUID** stickers.

```
git clone https://github.com/VolksRat71/bambu-ams-tag-ui.git ~/bambu-ams-tag-ui
cd ~/bambu-ams-tag-ui
./install.sh
```

Then open **AMS Tag Writer** from Applications or Spotlight. If your account can't change the main Applications folder, the installer uses the one in your home folder.

The first time, let it use your local network so it can reach the printer. Keep the `bambu-ams-tag-ui` folder where it is, since the app runs from it.

## Good to know

- Bambu signs its tags, so only exact copies of real tags work. You can't make custom colors.
- Each AMS slot reads one side of the spool: slots 1 and 3 the right, 2 and 4 the left. Two chips cover every slot.
- Tested on a P1S with one AMS. All four slots have read chips written with this app.
- The type you choose sets the slicer's filament settings, so match it to what is really on the spool.

## Privacy

The app only listens on your own computer. Your printer's IP address and serial number are saved in `~/.config/p1s`, and the access code in the Mac Keychain. Photos you match are never uploaded.

## For developers

- `.venv/bin/python test_tags.py` runs the app against a simulated chip that keeps losing contact.
- `.venv/bin/python build_site.py` rebuilds the guide in `docs/` after a change to `index.html`.

## Credits

- Tag data: [Bambu Lab RFID Library](https://github.com/queengooborg/Bambu-Lab-RFID-Library) (GPL-3.0). The installer downloads it; it isn't stored here. The color list in `docs/catalog.json` is made from it.
- Chip writing: [Proxmark3, Iceman fork](https://github.com/RfidResearchGroup/proxmark3).
- Spool model: [Overture 1KG Cardboard Spool](https://www.printables.com/model/1114294-overture-1kg-cardboard-spool) by DesignMeSilly, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), adapted. No commercial use.

## License

The code is [MIT](LICENSE). Two things in this repo are not covered by it:

- **Spool model** (`docs/spool.bin`, `spool-model/spool.bin` and the picture in `docs/preview.png`): CC BY-NC 4.0, so credit DesignMeSilly and no commercial use.
- **Color list** (`docs/catalog.json`): made from the GPL-3.0 tag library, so that project's terms apply.

This is a hobby project. It isn't made or endorsed by Bambu Lab.
