# Bank logos

The logos belong to the banks. Bankora is not affiliated with these banks. Each file comes from the bank's own official
website, downloaded on 26 December 2026. Colours and shapes are not changed, and no logo is drawn by us.

| File | Bank | Source |
| --- | --- | --- |
| `ubl.png` | UBL | https://www.ubldigital.com/Portals/_default/skins/ubldigital/NewHome/imgs/ubl-base-sprite.png (the site keeps its images in one file; this is the part at the top left, cut out without any other change) |
| `ubl-small.png` | UBL | The same file, the version without the slogan that the site uses in its footer |
| `meezan.png` | Meezan Bank | https://www.meezanbank.com/wp-content/themes/mbl/images/logo.png (the file as it is) |

## Not here yet

The websites of these banks refuse downloads by a program, so the website shows the name of the bank with a plain icon.
The page of the bank can be opened in a normal browser and the logo saved by hand.

| Bank | Official website | Address of the logo on its home page |
| --- | --- | --- |
| HBL | https://www.hbl.com/ | not known: the home page itself was refused (HTTP 403) |
| MCB | https://www.mcb.com.pk/ | https://www.mcb.com.pk/assets/images/mcb-logo.svg (refused, HTTP 403) |
| Allied Bank | https://www.abl.com/ | https://www.abl.com/wp-content/uploads/2024/01/abl-logo-22.png (refused, HTTP 403) |

To add one: save the file in this folder, add a line for it in `web/lib/banks.ts` with its width and height, and move its row to the first table.
