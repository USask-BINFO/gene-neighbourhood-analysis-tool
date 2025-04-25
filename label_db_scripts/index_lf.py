#! /usr/bin/env python3

"""
Script to index a label file for faster searching.
"""

import argparse
import time
from os import path

parser = argparse.ArgumentParser("Generate an index file for a large label file.")
parser.add_argument("label_file", type=str, help="Path to label file to index.")
parser.add_argument("--num_lines", "-n", type=int, default=10000, help="Number of lines per chunk.")

args = parser.parse_args()



if __name__ == "__main__":
    start = time.time()
    # Verify label file exists
    if not path.exists(args.label_file):
        raise FileNotFoundError(f"Label file {args.label_file} does not exist.")
    
    label_file = args.label_file
    index_file = args.label_file + ".idx"
    
    with open(label_file, "rb") as lf, open(index_file, "w") as idx:
        # Check the first line of the label file is a header line
        header = lf.readline()
        if not header.startswith(b"#"):
            raise ValueError("Label file does not start with a header line.")
        
        # Write header to index file
        idx.write("accession\toffset\n")

        # Main
        line_count = 0
        while True:
            offset = lf.tell()
            line = lf.readline()

            if not line:
                break # EOF

            if line_count % args.num_lines == 0:
                acc = line.split(b",")[0].decode()
                idx.write(f"{acc}\t{offset}\n")

            line_count += 1
    end = time.time()

    print(f"Indexed {line_count} lines from {args.label_file} to {index_file} in {end - start:.2f} seconds.")