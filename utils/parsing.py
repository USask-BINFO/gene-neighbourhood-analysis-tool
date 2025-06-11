from . import misc_functions
import os
from decimal import Decimal
import decimal

def allowed_file_extension(filename, allowed_extensions):
    """
    Checks if a file has an allowed extension.
    :param filename: str name of file
    :param allowed_extensions: list of str allowed extensions
    :return: True if filename has an allowed extension, else False
    """
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions

def verify_fasta(lines):
    """
    Verifies that the input matches fasta protein format.
    :param lines: a list of lines from input file and/or textarea
    :return: A dict with 'valid': [list of dict {'header': str, 'sequence': str}] and 'invalid': [list of dict {'line': str, 'error': str}] 
        OR a dict with only {'error': str} if a major error was found.
    """
    result = {'valid': [], 'invalid': []}
    valid_amino_acids = 'ARNDCEQGHILKMFPSTWYV'
    additional_amino_acids = 'UO'
    ambiguous_amino_acids = 'BZJ'
    entries = []
    if lines[0][0] != '>':
        return {'error': 'Invalid fasta input. Please ensure that the first line is a header line.'}

    for line in lines:
        if line[0] == '>':
            # Header line
            # Verify the previous header has a sequence, if not move it to invalid
            if entries and not entries[-1]['sequence']:
                invalid = entries.pop()
                result['invalid'].append({'line': invalid['header'], 'error': 'No sequence found for header. Please ensure that each header line is followed by sequence line(s).'})
            errorFlag = False
            entries.append({'header': line, 'sequence': ''})
        else:
            # Sequence line
            seq = line.upper().strip()

            # Translate the ambiguous amino acid chars to their valid counterparts (B -> N, Z -> Q, J -> L)
            seq = seq.translate(str.maketrans(ambiguous_amino_acids, 'NQL'))

            # Verify the sequence contains only valid or additional amino acid characters
            if any([char not in valid_amino_acids + additional_amino_acids for char in seq]):
                if errorFlag:
                    # If the previous sequence line was also invalid, add the current line to the previous entry
                    result['invalid'][-1]['line'] += '\n' + line
                else:
                    result['invalid'].append({'line': entries[-1]['header'] + '\n' + line, 'error': 'Invalid character in fasta input. Please ensure that non-header lines contain only valid amino acid symbols.'})
                    entries.pop()
                    errorFlag = True
            else:
                if not errorFlag:
                    entries[-1]['sequence'] += seq
                else:
                    continue
        
    result['valid'] = entries
    return result

def verify_psi_output(lines):
    """
    Verifies that the content of a file matches the expected output of PSI-BLAST (with the necessary formatting).
    :param file: lines passed from parse_file()
    :return:  A dict with 'valid': [list of valid lines] and 'invalid': [list of dict {'line': str, 'error': str}]
    """
    result = {"valid": [], "invalid": []}
    for line in lines:
        line = line.rstrip().split()
        # Valid format should be [qacc, sacc, pid, qlen, slen, evalue]
        if len(line) != 6:
            result['invalid'].append({'line': '\t'.join(line), 'error': f"Line has wrong number of items: {len(line)}. Expected 6."})
        else:
            invalid_flag = False
            for i in range(len(line)):
                # Can't check qacc since it could be any name

                # Check sacc is splitable on '|'
                if i == 1:
                    if len(line[i].split('|')) != 7: 
                        result['invalid'].append({'line': '\t'.join(line), 'error': f"Line item 2 ({line[1]}) doesn't match expected sacc format. Should contain 7 items delimited by '|'."})
                        invalid_flag = True
                        break
                
                # Check pid, qlen, slen can all be converted to float
                if i in range(2, 5):
                    try:
                        float(line[i])
                    except ValueError:
                        result['invalid'].append({'line': '\t'.join(line), 'error': f"Line items 3-5 ({line[2:5]}) must be numbers that can be converted to float."})
                        invalid_flag = True
                        break

                # Check eval can be converted with Decimal
                if i == 5:
                    try:
                        Decimal(line[i])
                    except decimal.InvalidOperation:
                        result['invalid'].append({'line': '\t'.join(line), 'error': f"Last line item ({line[5]}) should be the e-value and able to be interpreted with Decimal."})
                        invalid_flag = True
                        break

            if not invalid_flag:
                result['valid'].append('\t'.join(line))
            
    return result

def verify_label(lines):
    """
    Verifies that the content of a file matches the expected format of the match labelling file.
    :param file: lines passed from parse_file()
    :return:  A dict with 'valid': [list of valid lines] and 'invalid': [list of dict {'line': str, 'error': str}]
    """
    result = {'valid': [], 'invalid': []}

    header = None

    format_flag = False # False for old format, True for new format

    if lines[0][0] == '#':
        header = lines.pop(0)

        # Check if the header is in the new format
        if len(header.split(',')) >= 3:
            format_flag = True

        header = ','.join(header.split())
        result['valid'].append(header)


    elif lines[0].lower().startswith('accession') or lines[0].lower().startswith('all_accessions'):
        header = lines.pop(0)
        result['valid'].append("#" + ','.join(header.split()))

        if len(header.split(',')) >= 3:
            format_flag = True
    
    for line in lines:
        # Make sure lines are comma-separated
        line = ','.join(line.split())

        if format_flag:
            # Label file is in the new format
            line = line.rstrip().split(',')

            # Valid format = 'accession','label','e_value','class_1_label','class_1_hex_colour',...,'class_n_label','class_n_hex_colour'
            if len(line) < 3:
                result['invalid'].append({'line': ','.join(line), 'error':f"Line has too few items: {len(line)}. Expected >= 3."})

            else:
                if line[1].strip() == "" and line[2].strip() == "":
                    result['valid'].append(','.join(line)) # Added flag for new LF format having blanks for colour-only lines
                    continue
                
                try:
                    Decimal(line[2])
                except decimal.InvalidOperation:
                    result['invalid'].append({'line': '\t'.join(line), 'error': f"Third line item ({line[2]}) should be the e-value and able to be interpreted with Decimal."})
                    continue

                result['valid'].append(','.join(line))

        
        else:
            # Label file is in the old format
            line = line.rstrip().split(',')
            # Valid format = 'accession' + '\t' + 'label' + '\t' + 'e_value'
            if len(line) != 3:
                result['invalid'].append({'line': '\t'.join(line), 'error': f"Line has too many items: {len(line)}. Expected 3. If using the new format, ensure the file is comma-separated."})
            else:
                # Not really any way to check if match_name and query_name are valid since they can be pretty much any string
                # But can check if line[2] (evalue) is a number
                try:
                    Decimal(line[2])
                except decimal.InvalidOperation:
                    result['invalid'].append({'line': '\t'.join(line), 'error': f"Last line item ({line[2]}) should be the e-value and able to be interpreted with Decimal."})
                    continue

                result['valid'].append(','.join(line))
    
    return result

def parse_file(file, format, text=False):
    """
    Verifies the provided file matches the specified format, and returns the validated file. E.g.,
    extra step to make sure the file doesn't contain anything malicious.
    If it's fasta format, verifies that each header is valid, and each sequence contains only valid
        amino acid characters.
    If it's psiblast output, verifies that each line contains the expected entries.
    If it's a label file, verifies that each line consists of 'match_name   query_name    e_value'
    :param file: FileStorage object from Flask uploaded as input on the web app.
    :param format: One of [query, psiblast, label]
    :return: A dict with the validated file or an error message if the file was invalid.
    """
    if not text:
        if format == 'query':
            # Verify file contents are in protein fasta format
            if not allowed_file_extension(file.filename, ['fasta']):
                return {'invalid': [{'error': 'Invalid file extension. Please upload a .fasta file.', 'line': ''}]} 
            lines = file.read().decode('utf-8').splitlines()
            lines = [line for line in lines if line.strip() != '']
            return verify_fasta(lines)
        
        elif format == 'psiblast':
            if not allowed_file_extension(file.filename, ['out']):
                return {'invalid': [{'error': 'Invalid file extension. Please upload a .out file.', 'line': ''}]} 
            lines = file.read().decode('utf-8').splitlines()
            lines = [line for line in lines if line.strip() != '']
            return verify_psi_output(lines)

        elif format == 'label':
            if not allowed_file_extension(file.filename, ['label', 'csv', 'tsv']):
                return {'invalid': [{'error': 'Invalid file extension. Please upload a .label/.csv file.', 'line': ''}]} 
            lines = file.read().decode('utf-8').splitlines()
            lines = [line for line in lines if line.strip() != '']
            return verify_label(lines)
        
        else:
            return {'invalid': f'Invalid format: {format}. Accepted formats: query, psiblast, label.'}
        
    else:
        # If the input is from a textarea
        if format == 'query':
            lines = file.splitlines()
            lines = [line for line in lines if line.strip() != '']
            return verify_fasta(lines)
        
        elif format == 'psiblast':
            lines = file.splitlines()
            lines = [line for line in lines if line.strip() != '']
            return verify_psi_output(lines)
        
        elif format == 'label':
            lines = file.splitlines()
            lines = [line for line in lines if line.strip() != '']
            return verify_label(lines)
        
        else:
            return {'error': f'Invalid format: {format}. Accepted formats: query, psiblast, label.'}

def generate_file(valid, format, job_dir, filename=None):
    """
    Generates a file in the job directory from the validated entries, based on the format. 
    :param valid: The validated entries from input, returned by parse_file().
    :param format: Either query or psiblast or label
    :param job_dir: The location of the output job directory.
    :param filename: The desired filename. If not provided uses Job ID
    :return: A string filename of the generated file
    """
    if format == 'query':
        if not filename:
            filename = os.path.basename(job_dir) + '.fasta'
        #os.mkdir(os.path.join(job_dir, 'input'))
        output_file_location = os.path.join(job_dir, filename)
        with open(output_file_location, 'w') as output_file:
            for entry in valid:
                output_file.write(entry['header'] + '\n')
                output_file.write(entry['sequence'] + '\n')
        return filename
    
    elif format == 'psiblast':
        if not filename:
            filename = os.path.basename(job_dir) + '.out'
        output_file_location = os.path.join(job_dir, filename)
        with open(output_file_location, "w") as output_file:
            for line in valid:
                output_file.write(line + '\n')
        return filename
    
    elif format == 'label':
        if not filename:
            filename = os.path.basename(job_dir) + '.label'
        output_file_location = os.path.join(job_dir, filename)
        with open(output_file_location, "w") as output_file:
            for line in valid:
                output_file.write(line + '\n')
        return filename
    
    else:
        # Invalid format
        return None

