#! /usr/bin/env bash

# Script to sort the very large label files based on the accession numbers (first column)
# First line of label file should be the header
#  E.g., #Accession,Label,E-value,Tier_1_Label,Tier_1_Colour,Tier_2_Label,Tier_2_Colour,...
# Designed for the Defense Finder data label file which is:
#  #Accession,Label,E-value,Defense_System,Defense_System_Colour,Defense_Subsystem,Defense_Subsystem_Colour

# Usage: sort_lf.sh <input_file> <output_file>
# Example: sort_lf.sh label_file.txt sorted_label_file.txt

# Print help message if the script has -h or --help
if [[ "$1" == "-h" || "$1" == "--help" ]]; then
    echo "Usage: $0 <input_file> <output_file>"
    echo "Sorts the input file based on the accession numbers (first column)."
    echo "Writes to the output file."
    exit 0
fi

# Check if the correct number of arguments is provided
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <input_file> <output_file>"
    exit 1
fi

# Verify the input file exists
if [ ! -f "$1" ]; then
    echo "Input file $1 does not exist."
    exit 1
fi

# Get the header
IFS= read -r header < "$1"
echo "$header" > "$2"

# Sort
tail -n +2 "$1" | sort -t, -k1,1 >> "$2"
