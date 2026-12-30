# CardLens | Fake ID Card Detector

CardLens checks a photo or scan of a fictional Northvale University ID against 100 registered cards. It reads the EAN-8 barcode, compares seven areas of the card and explains a **Genuine**, **Suspicious** or **Fake** result. A reviewer can open the reference image and inspect the highlighted differences.

## Run the offline demo

Use Python 3.11 or 3.12. In a VS Code terminal, open the folder containing `app.py` and run the following commands.

```sh
python -m pip install -r requirements.txt
python app.py --demo
```

Open [CardLens on localhost](http://127.0.0.1:5050/). On first launch, the app prepares the sample images and reference cards. Keep the terminal open. Press Ctrl+C to stop the server. The offline demo reads `students.csv` and needs no MySQL service.

### Try a valid barcode with a changed name

1. Click **Browse files** and select `samples/maya.png`. Maya Nair's original card should return **Genuine**.
2. Choose **Check another ID** and upload [the changed-name sample](examples/NameTest-NV-26-1045.png). The barcode still identifies Maya, but the card says Anika Varma.
3. Expand **Compare with registry**. The expected verdict is **Fake**, with only the name highlighted.

| Test image | Expected verdict | Reason |
| --- | --- | --- |
| `samples/leah.png` | Genuine | All seven regions match. |
| `samples/altered.png` | Fake | The portrait differs. |
| `samples/swapped.png` | Fake | The barcode belongs to a different student. |
| `samples/blurred.png` | Suspicious | The barcode cannot be read reliably. |
| `samples/unregistered.png` | Suspicious | The barcode has no registry entry. |

For a photo, keep all four corners visible. Choose **Align photo** to rotate or crop the image and check it again. The server accepts JPEG, PNG and WebP files up to 10 MB.

## Architecture

```mermaid
flowchart TD
    A["Upload or camera"] --> B["Browser preview and optional alignment"]
    B --> C["Python server · POST /check"]
    C --> D{"Usable image and valid EAN-8?"}
    D -->|No| S["Suspicious"]
    D -->|Yes| E["Look up the barcode"]
    M[("MySQL students")] -->|MySQL mode| E
    V["students.csv"] -->|Offline mode| E
    E --> F{"Student found?"}
    F -->|No| S
    F -->|Yes| G["Compare seven image regions"]
    R["Local and issued reference cards"] --> G
    G --> H{"Comparison result"}
    H -->|All regions match| I["Genuine"]
    H -->|Strong conflict| J["Fake"]
    H -->|Inconclusive| S
    I --> K["Show verdict, reasons and available evidence"]
    J --> K
    S --> K
```

## How a card is checked

- **Barcode.** `barcode.py` samples 13 horizontal lines. It checks EAN-8 guard patterns and the check digit, requiring at least five consistent reads with no conflicting valid code.
- **Registry.** `database.py` finds the student by barcode. Their student number identifies the reference images. The local and issued versions cover the two supported font layouts.
- **Image comparison.** `detector.py` converts each image to grayscale at 400 × 250 pixels. It compares the university header, student number, name, portrait, program, expiry and barcode layout using normalized cross-correlation, allowing two pixels of movement in each direction.
- **Decision.** A genuine match requires all seven regions to pass against one complete reference. A strong identity conflict on an otherwise matching layout can trigger Fake. Unreadable codes, missing records and inconclusive comparisons go to manual review. Scores measure visual similarity, not the probability of fraud.

## Run with MySQL

Start MySQL Server 8 and stop any running offline demo. For the first run, create and verify the demo database.

```sh
python database.py
```

This runs `students.sql` and compares the 100 records in `cardlens_demo.students` with the CSV. Existing keys are skipped. Use a dedicated demo schema. Start the application with the following command on subsequent runs.

```sh
python app.py
```

Enter your MySQL password at the prompt. The default connection uses root at 127.0.0.1 on port 3306. Set `MYSQL_HOST`, `MYSQL_PORT` and `MYSQL_USER` to change those settings. Setup requires permission to create the database and table, insert records and read them. The running application only needs read access. Keep credentials out of the repository.

## Project files

| File | Responsibility |
| --- | --- |
| `index.html`, `style.css`, `app.js`, `align.js` | Uploads, webcam, perspective correction and result display |
| `app.py` | Local Python web server and verification endpoint |
| `barcode.py`, `detector.py` | Barcode decoding, image comparisons and decisions |
| `database.py`, `students.sql`, `students.csv` | Registry access and fictional student data |
| `generate.py`, `portraits/`, `issued.tar.xz` | Generate local samples and unpack the original reference artwork |
| `test_cards.py`, `examples/` | Automated checks and three changed-name test images |

## Tests

```sh
python -m unittest -v test_cards
```

The tests run offline. They cover 100 local cards, 100 issued cards, font differences, barcode validation, changes to names and portraits, swapped barcodes, blur and unknown codes. They do not measure accuracy on real IDs or exercise a live MySQL server.

## Limitations

This prototype supports the fictional Northvale card layout. It compares printed regions visually and does not read the text, check the expiry date against today's date, verify the issuer or identify the person holding the card. An exact copy can pass. Glare, cropping and unsupported fonts can cause false warnings.

The server processes uploads in memory. Use fictional cards only. The demo reference images are accessible to anyone with access to the local application. A person should verify any real access decision with the issuer.
