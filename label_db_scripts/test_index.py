#! /usr/bin/env python3

# import bisect

# index_filename = "sorted_quarter.csv.idx"
# label_filename = "sorted_quarter.csv"

# accessions = []
# offsets = []

# with open(index_filename, "r") as index_file:
#     # Skip the header lines
#     index_file.readline()

#     for line in index_file:
#         acc, offset = line.strip().split()
#         accessions.append(acc)
#         offsets.append(int(offset))

# def find_offsets(target_acc):
#     # Perform binary search to find the index before the target accession
#     index = bisect.bisect_left(accessions, target_acc)
#     if index == 0:
#         # Either accession is the first accession, or not in the file
#         start = offsets[0]
#         end = offsets[0]
#     elif index == len(accessions):
#         # Accession is after the last accession in the index file, or not in the file
#         start = offsets[-1]
#         end = None
#     else:
#         # Accession is between two accessions in the index file
#         start = offsets[index - 1]
#         end = offsets[index]
    
#     return start, end

# def find_target_line(label_file_path, target, start, end):
#     with open(label_file_path, "rb") as label_file:
#         label_file.seek(start)

#         while True:
#             line = label_file.readline()
            
#             if not line:
#                 break # EOF

#             # Check if we have the right line
#             line_str = line.decode().strip()
#             if line_str.split(",")[0] == target:
#                 return line_str
            
#             pos = label_file.tell()
#             if end is not None and pos > end:
#                 break
#     return None

from Index import LabelIndex
import time
if __name__ == "__main__":
    index = LabelIndex("/u1/output/label_files/df_data_label_sorted.csv")

    pos_tests = [
        "XIM22562.1",
        "TNL78056.1",
        "1VY8_M",
        "AEE57976.1",
        "BCI38296.1",
        "YP_500940.1",
        "YP_500432.1",
        "YP_010664294.1"
    ]

    neg_tests = [
        "00000000.1",
        "ZZZZZZZZ.9",
        "accession",
        "DNE"
    ]

    start = time.time()
    for test in pos_tests:
        line = index.search(test)
        print(f"{test}\n{line}\n")
    end = time.time()
    print(f"Positive tests took {end - start:.2f} seconds.")
    start = time.time()
    for test in pos_tests:
        line = index._bad_search(test)
        print(f"{test}\n{line}\n")
    end = time.time()
    print(f"Bad search tests took {end - start:.2f} seconds.")
    print()
    for test in neg_tests:
        line = index.search(test)
        print(f"{test}\n{line}\n")