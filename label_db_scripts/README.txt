The scripts in this directory are designed to generate and read from byte
index files for large label files (files too large to load into RAM). To 
generate a index file, first sort the label CSV with sort_lf.sh:
    ./sort_lf.sh <label_file> <output_file>
When your label file is sorted, you can generate the index with index_lf.py:
    ./index_lf.py <label_file> --num_lines <NUM_LINES>
Which will write a <label_file>.idx to the same directory as <label_file>.
-n/--num_lines is optional and defaults to 10000. It specifies how many 
lines to read per byte offset.
Once the index file is generated (and in the same directory as the label
file), you can use the class in Index.py (LabelIndex) to rapidly search
the label file. You initialize the LabelIndex into a variable called
index with the following Python code:
    index = LabelIndex(label_filename)
If no index file is found in the same directory, it will print a warning
and default to bad O(N) search through the whole file for each accession.
You can use then use the search() method to find a given accession:
    index.search(str accession)
If the accession is in the label file (first column), it will return
the line from the label file, else it returns None.

Note that the pipeline uses a copy of Index.py in AcrVis/scripts/Index.py.