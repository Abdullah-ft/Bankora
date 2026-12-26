# Logos of the banks and SBP

The logos belong to the banks and to the State Bank of Pakistan (SBP). Bankora is not affiliated with these banks or SBP.
Colours and shapes are not changed, and no logo is drawn by us. The original files are in `assets/logo_originals`.

All files are SVGs with a transparent background. White parts that belong to a logo are still white. The website gives
every bank logo the same area (`web/lib/banks.ts`, `web/components/bank-mark.tsx`). In the dark theme the bank logos stand
on a white plate, because the dark letters of Allied and Meezan could not be read there and a logo may not be recoloured.

| File | Whose logo | Where it comes from | Pixels that clearly differ from the source |
| --- | --- | --- | --- |
| `hbl.svg` | HBL | Traced by a program from `imageHBL-Logo.png`. The logo in it is only 265 pixels wide, so at a very large size its corners look slightly round | 0.02% |
| `ubl.svg` | UBL | Traced by a program from `UBL-logo.png`. Without the slogan, as UBL shows it in the footer of its own website | 0.11% |
| `abl.svg` | Allied Bank | Traced by a program from `ABL-Logo.png` | 0.06% |
| `mcb.svg` | MCB | The original vector shapes from MCB's own Schedule of Charges (PDF page 3), without the line "Bank for Life". `MCB-Logo.jpg` was not used: it has the mark of another website and other colours | Not traced |
| `meezan.svg` | Meezan Bank | Traced by a program from the picture (1074 x 315 pixels) in Meezan's own Schedule of Charges | 0.54% |
| `sbp.svg` | State Bank of Pakistan | Traced by a program from `SBP-logo.png` | 0.13% |
