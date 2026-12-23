# Raw data (not in git)

I made the four CSV files for this folder with the module's `library_data_generator.ipynb` in Google Colab.
I typed my student ID as `U5558724`. My lecturer said by email that `U5558724` or `5558724` are both fine,
but the generator uses the exact text, so to make the same files again type `U5558724`.
My layout is variant B, so fines are whole pence in `loans.fine_pence`.

I have not committed the files, because the brief says not to share generated files.
My private copies are in Google Drive and in Documents/IB9SR0 on my Mac. I copy them into this folder
and check each file's SHA-256 fingerprint with `shasum -a 256 data/raw/*.csv`.

| File | Rows (without header) | SHA-256 (first 12) |
| --- | --- | --- |
| branches.csv | 8 | 1d3defb624f8 |
| items.csv | 1,200 | 8ceebed34d8c |
| members.csv | 832 | 500acddc63ec |
| loans.csv | 6,060 | 513f33e7f325 |

`data_dictionary.md` came with the files. It lists the columns of each file.
