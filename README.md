# CardLens

Check a fictional Northvale University ID against 100 sample records. The first launch creates the cards in `registry` and the seven demonstration images in `samples`.

## If CardLens is already installed

1. Stop the old Python server with Ctrl+C in its terminal.
2. Extract this project to a separate folder. Keep `issued.tar.xz` beside `app.py`. CardLens opens it automatically.
3. In VS Code, open the new folder containing `app.py`. Use the same Python interpreter as before.
4. If you already have the 100 MySQL records, run `python app.py` and enter your password. No database changes are required. For CSV mode use `python app.py --demo`.
5. Once the server starts, visit [CardLens](http://127.0.0.1:5050) and refresh with Ctrl+F5. Test Maya’s original `NV-26-1045.png` from the downloaded set.

## Why the font warning is fixed

The downloaded PNGs and the locally generated cards can use different fonts. The app keeps the original artwork in `issued.tar.xz` and prepares exact pixel copies in `issued/` on first launch. It generates local images in `registry/` using the same method as the earlier version. It never adds uploaded photos to either reference set.

After the barcode lookup, CardLens checks the local reference for that student. If any area falls below its threshold, it also checks the issued reference. A Genuine result requires all seven areas to pass on a single reference. When neither passes, the app shows the closest complete reference. The thresholds, student records and EAN-8 checks are unchanged. New fonts outside these two layouts may still be flagged.

## Start in VS Code

1. Extract the ZIP and open the **CardLens** folder containing `app.py`.
2. Select a Python 3.11 or 3.12 interpreter. For F5, install the Python and Python Debugger extensions from Microsoft.
3. In **Terminal → New Terminal**, install dependencies once.

   ```sh
   python -m pip install -r requirements.txt
   ```

4. In **Run and Debug**, choose **CardLens • Offline demo** and press **F5**.
5. Open [CardLens](http://127.0.0.1:5050). Keep the server running while you use the page. Stop with **Shift+F5**.

The offline demo reads the CSV file. To run it directly in the terminal, use `python app.py --demo`. On Windows you can use `py` in place of `python`.

## Use MySQL for the first time

Start MySQL Server 8. Stop any running offline demo. In Run and Debug, choose **CardLens • Set up MySQL** once, then **CardLens • Run with MySQL**. Press F5 for each step. Enter your local MySQL password when prompted. The terminal hides the characters you type.

You can also do these steps in the terminal.

```sh
python database.py
python app.py
```

Defaults are root on 127.0.0.1, port 3306. Set MYSQL_USER, MYSQL_HOST or MYSQL_PORT to change them. The setup script runs `students.sql` and verifies the registry against `students.csv`. Use a fresh demo schema. Setup needs privileges to create the database and table, insert records and read them. The running app only needs read access.

## Try the samples

| Image | Expected result | What to check |
| --- | --- | --- |
| leah.png, maya.png, arjun.png | Genuine | All seven areas match. |
| altered.png | Fake | The portrait differs. |
| swapped.png | Fake | Maya's barcode appears on Leah's card. |
| blurred.png | Suspicious | The barcode cannot be read reliably. |
| unregistered.png | Suspicious | The barcode has no matching record. |

Select **Browse files** or **Use camera**. For tilted photos, choose **Align photo** and move the four dots to the card corners. Expand **Compare with registry** to see which areas differ.

## Checks and limits

The detector reads an EAN-8 barcode and checks its final digit. It uses the barcode to find a record and compares seven regions with the corresponding PNG using normalized cross-correlation. Run `python test_cards.py` for the offline tests. To recreate every demo image, run `python generate.py`. Keep unrelated photos outside the generated folders.

Use fictional data only. A copied card can match. Glare and blur can cause errors. The scores measure visual similarity. The app does not verify the issuer, the person holding the card or the current validity of the expiry date. Review real access decisions with the issuer.
