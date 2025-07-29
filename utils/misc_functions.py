import os
import string
import random
import re
from Bio import SeqIO

def alpha_numeric_sort_key(s):
    """
    Splits a file/dir string name into a lexigraphical and a numeric part, to do a human-style sort.
    For sorting the GNAT output directory e.g., cluster_1, cluster_2, ..., cluster_10
    :param s: Str file/dir name
    return: (str prefix, int num)
    """
    split_str = s.rsplit("_", 1)
    if len(split_str) > 1:
        prefix, num = split_str
        num = re.match(r"\d+", num.split('.')[0])

        return (prefix, int(num.group())) if num else (s, float('inf'))
    else:
        return (s, float('inf'))

def make_tree(path):
    tree = dict(name=os.path.basename(path), children=[], is_directory=True)
    try: lst = os.listdir(path)
    except OSError:
        pass #ignore errors
    else:
        html_files = []
        directories = []
        files = []
        for name in lst:
            if not name.startswith('.'): #and not name.endswith('.gb'): # Ignore hidden files and .gb files
                fn = os.path.join(path, name)
                if os.path.isdir(fn):
                    directories.append(make_tree(fn))
                else:
                    if name.endswith('.html'):
                        html_files.append({"name": name, "is_directory": False, "path": '/'.join(fn.split('/')[3:])})
                    else:
                        files.append({"name": name, "is_directory": False, "path": '/'.join(fn.split('/')[3:])})

        tree['children'] = sorted(html_files, key=lambda k: alpha_numeric_sort_key(k['name'])) + sorted(directories, key=lambda k: alpha_numeric_sort_key(k['name'])) + sorted(files, key=lambda k: alpha_numeric_sort_key(k['name']))  # Sort directories above files (both alphabetically)

    return tree

def make_tree_deprecated(path):
    tree = dict(name=os.path.basename(path), children=[], is_directory=True)
    try: lst = os.listdir(path)
    except OSError:
        pass # ignore errors
    else:
        for name in lst:
            if not name.startswith('.'): # Ignore hidden files
                fn = os.path.join(path, name)
                if os.path.isdir(fn):
                    tree['children'].append(make_tree_deprecated(fn))
                else:
                    tree['children'].append({"name": name, "is_directory": False, "path": '/'.join(fn.split('/')[3:])})
    tree['children'] = sorted(tree['children'], key=lambda k: k['name']) # Sort alphabetically
    return tree

def generate_random_string(length=10):
    characters = string.ascii_letters + string.digits
    characters = [i for i in characters if i not in ["O", "0", "l", "I"]]
    random_string = ''.join(random.choice(characters) for i in range(length))
    return random_string

def get_loading_info(job_dir):
    """
    Get the loading information from '.loading_info.txt' in the job directory.

    :param job_dir: The job directory

    :return: A tuple (list, bool) containing: [0] the str contents of '.loading_info.txt'; [1] a bool indicating if the file ends with "Job finished". (None, None) if the file does not exist.
    """
    loading_info_path = os.path.join(job_dir, '.loading_info.txt')

    if os.path.exists(loading_info_path):
        with open(loading_info_path, 'r') as f:
            lines = [line.strip() for line in f.readlines()]
            return lines, "Job finished" in lines[-1]
    else:
        clinker_loading_info_path = os.path.join(job_dir, '.loading_clinker.txt')
        if os.path.exists(clinker_loading_info_path):
            # Check last line of the file equality to "Job finished!"
            with open(clinker_loading_info_path, 'r') as f:
                lines = [line.strip() for line in f.readlines()]
                if lines[-1] == "Job finished!":
                    return lines, True
                else:
                    return lines, False
            # jobID = os.path.basename(job_dir).split('/')[-1]
            # output_file_path = os.path.join(job_dir, f"{jobID}_manual.html")
            # if not os.path.exists(output_file_path):
            #     with open(clinker_loading_info_path, 'r') as f:
            #         lines = [line.strip() for line in f.readlines()]
            #         return lines, False
            # else:
            #     with open(clinker_loading_info_path, 'r') as f:
            #         lines = [line.strip() for line in f.readlines()]
            #         return lines, True
        else:
            merge_loading_info_path = os.path.join(job_dir, '.loading_merge.txt')
            if os.path.exists(merge_loading_info_path):
                with open(merge_loading_info_path, 'r') as f:
                    lines = [line.strip() for line in f.readlines()]
                    if lines[-1] == "Job finished":
                        return lines, True
                    else:
                        return lines, False
            else:
                return None, None

def get_job_parameters(job_dir):
    """
    Extract lines from job_dir/job_parameters.txt if it exists.

    :param job_dir: The job directory

    :return: A list of lines from the file if it exists, otherwise None
    """
    job_parameters_path = os.path.join(job_dir, 'job_parameters.txt')

    if os.path.exists(job_parameters_path):
        with open(job_parameters_path, 'r') as f:
            return [line.strip() for line in f.readlines()]
    else:
        return None

def count_cds_features(genbank_file_string):
    """
    Count the number of CDS features in a GenBank file.

    :param genbank_file: A string of the GenBank file's contents

    :return: The number of CDS features
    """
    matches = re.findall(r'\sCDS\s', genbank_file_string)
    return len(matches)

def check_email(email):
    """
    Make sure an email address looks valid.

    :param email: The email address string to check.

    :return: True if the email address is valid, False otherwise.
    """
    return re.match(r"[^@]+@[^@]+\.[^@]+", email) is not None

def insert_time_elapsed(time_elapsed, job_dir):
    """
    Insert the time elapsed into the '.loading_info.txt' file in the job directory.

    :param time_elapsed: The time elapsed string
    :param job_dir: The job directory
    """
    lines, success = get_loading_info(job_dir)

    if success and lines:
        lines.append(lines[-1])
        lines[-2] = f"Time elapsed: {time_elapsed}"

    if os.path.exists(os.path.join(job_dir, '.loading_info.txt')):
        loading_info_path = os.path.join(job_dir, '.loading_info.txt')
    elif os.path.exists(os.path.join(job_dir, '.loading_clinker.txt')):
        loading_info_path = os.path.join(job_dir, '.loading_clinker.txt')
    else:
        return
    
    with open(loading_info_path, 'w') as f:
        f.write('\n'.join(lines))

def update_genbank_file(gb_path, out_path, plot_data):
    """
    Function for Tab 4 trimming GB files based on trimmed clinker plot.
    """
    # # Parse out the start and end from plot_data
    # cluster = plot_data['clusters'][0]
    # print(cluster.keys())

    # for locus in cluster['loci']:

    #     for key in locus:
    #         if type(locus[key]) == dict:
    #             print(locus[key].keys())
    #         elif type(locus[key]) == list:
    #             print(f"locus[{key}][0]: {locus[key][0]}")
    #         else:
    #             print(f"locus[{key}]: {locus[key]}")

    #     trim_left_gene = locus.get('_trimLeft')
    #     trim_right_gene = locus.get('_trimRight')

    #     print(trim_left_gene, trim_right_gene)

    # records = list(SeqIO.parse(gb_path, "genbank"))


    return