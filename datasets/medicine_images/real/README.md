# Photos of real packages

Eight photos by other people, from Wikimedia Commons, to test the app with real print: foil, stamps, dots, print on its side.
The batch numbers and dates below were read from the photos by eye.

**An answer here says nothing about the real product.** The records in the app are made up. For five photos there is a test
record copied from the photo (reference code `SAMPLE-PHOTO-…`), so the whole check can be shown. One of them has a wrong date
on purpose. The others show no batch number that the app can read. Then “Unable to verify” is the right answer, and the result
says what is missing and which active ingredient was recognised.

| Photo | Package | Printed on it | Test record | Expected answer |
| --- | --- | --- | --- | --- |
| `cetcip-strip.jpg` | Cetcip 10 mg, Cipla. Black stamp on gold foil | B.No. DF 8262, MFD JUL.08, EXP JUN.11 | The same | Appears genuine |
| `chlordiazepoxide-tub.jpg` | Chlordiazepoxide 5 mg, tub. Batch and date on their side | B.N. 1067B, Exp 04 2009 | The same | Appears genuine |
| `oxycodon-blister.jpg` | Oxycodon-HCl Winthrop 10 mg, German blister | Ch.-B. 6230058, Verw. bis 02/2020 | Says 02/2019, wrong on purpose | Suspicious |
| `iverheal-strip.jpg` | Iverheal 12, one strip on a pile | B.NO.TI-490009, MFD.07/2021, EXP.06/2024 | The same | Appears genuine |
| `neorelax-strip.jpg` | Neorelax MR. Wide purple stamp on foil, on its side | B.No.446AG710, MFD.06/2017, EXP.05/2020 | The same, but the stamp is misread. With batch number, dates and the full strength (4 mg / 100 mg / 325 mg) typed in, it appears genuine | Unable to verify |
| `welset-strip.jpg` | Welset-650, torn strip | B.No.SHY 0180, the dates are partly torn off | The medicine, without this batch | Unable to verify |
| `amoxicillin-box.jpg` | Amoxicillin 500 mg, Bristol. Front of the box | No batch or date on this side | None | Unable to verify |
| `lopex-box.jpg` | Lopex 2 mg, Orion. Box and blister from above | No batch or date on this side | The medicine, without a batch | Unable to verify |

The first two and Iverheal are long past their expiry date, and the result says so first.

`npm run check:samples -- datasets/medicine_images/real` runs only these photos, compares the answers with this table and shows what was read.

## Authors and licenses

All photos were made smaller. The oxycodon, Iverheal, Welset and Lopex photos were also cropped to one package. The changed
photos have the same license as the originals.

| Photo | Original | Author | License |
| --- | --- | --- | --- |
| `cetcip-strip.jpg` | [Cetirizine10.JPG](https://commons.wikimedia.org/wiki/File:Cetirizine10.JPG) | Kristoferb | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |
| `chlordiazepoxide-tub.jpg` | [Chlordiazepoxidetabletsgeneric.JPG](https://commons.wikimedia.org/wiki/File:Chlordiazepoxidetabletsgeneric.JPG) | Not named, uploaded by Doc James | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| `oxycodon-blister.jpg` | [GT-Oxycodon-Sicherheitsblister.jpg](https://commons.wikimedia.org/wiki/File:GT-Oxycodon-Sicherheitsblister.jpg) | GeoTrinity | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| `iverheal-strip.jpg` | [Ivermectin tablets (51710692835) (cropped).jpg](https://commons.wikimedia.org/wiki/File:Ivermectin_tablets_(51710692835)_(cropped).jpg) | Bundesministerium für Finanzen | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0) |
| `neorelax-strip.jpg` | [Thiocolchicoside-Aceclofenac-Paracetamol Tablet - Howrah 20170920111151.jpg](https://commons.wikimedia.org/wiki/File:Thiocolchicoside-Aceclofenac-Paracetamol_Tablet_-_Howrah_20170920111151.jpg) | Biswarup Ganguly | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0) |
| `welset-strip.jpg` | [Paracetamol 650.jpg](https://commons.wikimedia.org/wiki/File:Paracetamol_650.jpg) | Dineshkumar Nallaveerappan | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| `amoxicillin-box.jpg` | [Amoxicillin.JPG](https://commons.wikimedia.org/wiki/File:Amoxicillin.JPG) | Smile a While | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0) |
| `lopex-box.jpg` | [Lopex.jpg](https://commons.wikimedia.org/wiki/File:Lopex.jpg) | Styroks | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
