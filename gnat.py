# Main file for GNAT web server
import logging
from logging import StreamHandler
from flask.logging import default_handler
from flask import Flask, render_template, request, send_file, redirect, url_for, flash, get_flashed_messages
from utils.parsing import *
from utils.misc_functions import *
import os
import datetime
import subprocess
from celery import Celery
from celery.exceptions import Reject, WorkerLostError
import tempfile
import shutil
import json
from time import sleep
import secrets
import glob
from flask_mail import Mail, Message
from tempfile import TemporaryDirectory
from io import BytesIO

# Configuration things
app = Flask(__name__, template_folder='templates')

app.secret_key = secrets.token_urlsafe(16)

# -------------------------------------------------------------------------------
# Logging setup and config
# -------------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] {%(filename)s:%(lineno)d} --- %(message)s')

app.logger.info('GNAT starting up...')

# -------------------------------------------------------------------------------
# Constants
# -------------------------------------------------------------------------------
output_directory = '/u1/output/'
gnat_script_directory = '/home/njt694/gnat/utils/'
script_directory = '/home/njt694/gnat/utils/AcrVis/scripts/'
demo_job = '0729_i65'

# -------------------------------------------------------------------------------
# Celery setup and asynchronous tasks
# -------------------------------------------------------------------------------

# Utility function to deal with celery exceptions
def handle_exception(job_id, out_dir, exception):
    """
    Compartementalized code block to try write exception message to a job log file,
    if it exists. Also prints the message.
    :param job_id: JobID for the failed job
    :param out_dir: Job output directory
    :param exception: Exception object
    return: None
    """
    # print(f"[ DEBUG ] Running handle_exception with the following args: {locals()}")

    if exception.stderr:
        exception_message = exception.stderr.strip()
    else:
        exception_message = str(exception)

    job_dir = os.path.join(out_dir, job_id)

    # User-viewable error file existence check (changed from hidden, hidden is for me)
    # User doesn't need to know what line the scripts failed on
    err_file = os.path.join(job_dir, 'error.txt')
    # print(f"[ DEBUG ] Error file at {err_file}")
    if os.path.exists(err_file):
        # print(f"[ DEBUG ] Error file exists.")
        with open(err_file, 'r') as f:
            err_lines = f.readlines()
        err_lines = [line.strip() for line in err_lines]
    else:
        err_lines = [exception_message]
    # print(f"[ DEBUG ] Error lines: {err_lines}")

    if err_lines == ["Job failed running main.sh"]:
        hidden_err_file = os.path.join(job_dir, '.error.txt')
        if os.path.exists(hidden_err_file):
            with open(hidden_err_file, 'r') as f:
                h_err_lines = f.readlines()
            h_err_lines = [line.strip() for line in h_err_lines]
        else:
            h_err_lines = []

        if "No PSI-BLAST matches were found." in h_err_lines:
            err_lines = ["No PSI-BLAST matches were found."]

    fail_msg = "Job failed\n"
    for line in err_lines:
        if len(err_lines) > 1:
            if "Job failed running main.sh" not in line:
                if "Job failed" in line:
                    fail_msg += f"Error {line.split('Job failed ')[1]}\n"
                else:
                    fail_msg += f"Error: {line}\n"
            
        else:
            if "Job failed" in line:
                fail_msg += f"Error {line.split('Job failed ')[1]}\n"
            else:
                fail_msg += f"Error: {line}\n"

    # print(f"[ DEBUG ] Fail message: '{fail_msg}'")

    log_file = os.path.join(job_dir, '.loading_info.txt')
    # print(f"[ DEBUG ] Log file: {log_file}")
    if os.path.exists(log_file):
        # print(f"[ DEBUG ] Log file exists")
        with open(log_file, 'a') as f:
            f.write(fail_msg)

    for line in fail_msg.split('\n'):
        print(f"[ {job_id} ] {line}")

# Make sure redis-server is installed (sudo apt install redis-server)
# Check if it's installed with redis-server --version
# Run sudo systemctl start redis
#     sudo systemctl enable redis
# Then you can run the celery command in a screen
# Run celery with the following command: (MAKE SURE YOU'RE IN GNATENV WHEN YOU START IT)
# celery -A gnat.celery worker --loglevel=info --concurrency=16
# (also make sure you're in gnat/)
# You can also run flower to monitor the celery workers with:
# celery -A gnat.celery flower
# Note: the above commands are not neccessary anymore since I made systemd services for them
celery = Celery(
    __name__,
    broker="redis://127.0.0.1:6379/0",
    backend="redis://127.0.0.1:6379/0",
    broker_connection_retry_on_startup=True,
)

@celery.task(queue='query')
def run_pipe_query(input_file, database, jobID, out_job_dir, datatype, evalue, num_iterations, length_threshold, num_flanking_genes, pid_threshold, label_file, index_file):
    index_flag = True if index_file != '' else False

    args = [
        os.path.join(gnat_script_directory, 'gnat_main.sh'),
        '-q', input_file,
        '-s', script_directory,
        '-d', database,
        '-ot', jobID,
        '-ol', out_job_dir,
        '-e', evalue,
        '-i', num_iterations,
        '-l', length_threshold,
        '-n', num_flanking_genes,
        '-pid', pid_threshold,
        '-lf', label_file,
        '-if', index_file,
    ]

    if datatype != 'query':
        return render_template('index.html', title="GNAT Home", error=f'Invalid input type when running Query pipeline: "{datatype}". This error should never occur, please submit a bug report.')

    try:
        # Make sure job hasn't already run (check out for SVG map)
        if os.path.exists(os.path.join(out_job_dir, f"{jobID}_svg_map.txt")):
            print(f"[ {jobID} ] Error: Trying to run a job that has already been run.")
            raise Exception("Error: Trying to run a job that has already been run.")
        
        start_time = datetime.datetime.now()

        subprocess.run(args, check=True)

        time_elapsed = datetime.datetime.now() - start_time

        gb_dir = os.path.join(out_job_dir, jobID)

        insert_time_elapsed(str(time_elapsed), gb_dir)

    except subprocess.CalledProcessError as e:
        handle_exception(jobID, out_job_dir, e)
        raise Reject("Job failed due to subprocess error", requeue=False)
    
    except Exception as e:
        # The above except should handle it but in case it doesn't. Also for retry problem
        handle_exception(jobID, out_job_dir, e)
        raise Reject("Job failed unexpectedly", requeue=False)

    finally:
        try:
            notify_user(os.path.join(out_job_dir, jobID), jobID)
        except Exception as e:
            print(f"[ {jobID} ] Failed to notify user: {e}")

@celery.task(queue='psiblast')
def run_pipe_psiblast(input_file, database, jobID, out_job_dir, datatype, evalue, num_iterations, length_threshold, num_flanking_genes, pid_threshold, label_file, index_file):
    # Celery task to run the pipeline for PSI-BLAST input. Separated from Query since the query task takes much longer and PSI-BLAST input
    # designed to be fast. Kind of useless if you have to wait in the queue for all Query jobs to finish.

    args = [
        os.path.join(gnat_script_directory, 'gnat_main.sh'),
        '-p', input_file,
        '-s', script_directory,
        '-d', database,
        '-ot', jobID,
        '-ol', out_job_dir,
        '-e', evalue,
        '-i', num_iterations,
        '-l', length_threshold,
        '-n', num_flanking_genes,
        '-pid', pid_threshold,
        '-lf', label_file,
        '-if', index_file,
    ]

    if datatype != 'psiblast':
        return render_template('index.html', title="GNAT Home", error=f'Invalid input type when running PSI-BLAST pipeline: "{datatype}". This error should never occur, please submit a bug report.')

    try:
        # Make sure job hasn't already run (check out for SVG map)
        if os.path.exists(os.path.join(out_job_dir, f"{jobID}_svg_map.txt")):
            print(f"[ {jobID} ] Error: Trying to run a job that has already been run.")
            raise Exception("Error: Trying to run a job that has already been run.")
        
        start_time = datetime.datetime.now()

        subprocess.run(args, check=True)

        time_elapsed = datetime.datetime.now() - start_time

        gb_dir = os.path.join(out_job_dir, jobID)

        insert_time_elapsed(str(time_elapsed), gb_dir)

    except subprocess.CalledProcessError as e:
        print("[ DEBUG ] Handling exception...")
        print(f"[ DEBUG ] Job ID: '{jobID}', Job Dir: '{out_job_dir}', Exception: '{e}', E StdErr: '{e.stderr}'")
        handle_exception(jobID, out_job_dir, e)
        raise Reject("Job failed due to subprocess error", requeue=False)

    finally:
        try:
            notify_user(os.path.join(out_job_dir, jobID), jobID)
        except Exception as e:
            print(f"[ {jobID} ] Failed to notify user: {e}")

@celery.task(queue='clinker')
def run_clinker(gb_dir, plot_out_name, label_file_name, index_file_name):
    # gb_dir is the output directory (contains the GB files now). Dirname should be the jobID
    jobID = os.path.basename(gb_dir)

    files = glob.glob(os.path.join(gb_dir, '*.gb'))

    # Make sure job hasn't already run (check out for SVG map)
    if os.path.exists(os.path.join(gb_dir, f'.{jobID}_svg_map.txt')):
        print(f"[ {jobID} ] Error: Trying to run a job that has already been run.")
        raise Exception("Error: Trying to run a job that has already been run.")

    start_time = datetime.datetime.now()

    try:
        # Get all accessions from the files
        output_file = os.path.join(gb_dir, f'{jobID}.accessions')

        for file in files:
            subprocess.run([
                os.path.join(gnat_script_directory, 'AcrVis', 'scripts', 'extract_accessions.py'),
                file,
                output_file,
            ])

        # Make sure all accessions are unique
        subprocess.run([
            'sort', '-u', output_file, '-o', output_file
        ], check=True)

        # If an index file was provided, extract the accessions from it
        if index_file_name != '':
            subprocess.run([
                os.path.join(gnat_script_directory, 'AcrVis', 'scripts', 'get_index_subset.py'),
                index_file_name,
                index_file_name[:-4],
                output_file,
                os.path.join(gb_dir, f'{jobID}.tmp'),
            ])
        else:
            # If no index file was provided, just make a blank file
            subprocess.run([
                'touch', os.path.join(gb_dir, f'{jobID}.tmp')
            ])
        
        # Merge the index tmp file and the label file (if the label file is not blank, else just use the tmp file as the label file)
        if os.path.getsize(label_file_name) > 0:
            subprocess.run([
                os.path.join(gnat_script_directory, 'AcrVis', 'scripts', 'modify_label_file.py'),
                label_file_name,
                '-l', os.path.join(gb_dir, f'{jobID}.tmp'),
            ])
            # Delete the tmp file
            subprocess.run([
                'rm', os.path.join(gb_dir, f'{jobID}.tmp')
            ])
        else:
            # If the label file is blank, just use the tmp file as the label file
            subprocess.run([
                'mv', os.path.join(gb_dir, f'{jobID}.tmp'), label_file_name
            ])

        with open(os.path.join(gb_dir, '.loading_clinker.txt'), 'a') as f:
            f.write('\nLabel file created.')
        
        # Make the svg map file
        svg_map_filename = os.path.join(gb_dir, f'.{jobID}_svg_map.txt')

        if not os.path.exists(svg_map_filename):
            subprocess.run([
                'touch', svg_map_filename
            ])

        subprocess.run([
            os.path.join(gnat_script_directory, 'AcrVis', 'scripts', 'run_clinker_main.sh')] +
            files + [
            '-p', plot_out_name,
            '-lf', label_file_name,
            '-gf', 'true',
            '-sm', svg_map_filename
        ])

        # Add "Job finished" to loading info file
        with open(os.path.join(gb_dir, '.loading_clinker.txt'), 'a') as f:
            f.write('\nJob finished!')

        time_elapsed = datetime.datetime.now() - start_time

        insert_time_elapsed(str(time_elapsed), gb_dir)
        
    except subprocess.CalledProcessError as e:
        handle_exception(jobID, output_directory, e)
        return render_template('index.html', title="GNAT Home", error=f'Error running clinker: {e}')
    
    finally:
        try:
            notify_user(gb_dir, os.path.basename(gb_dir))
        except Exception as e:
            print(f"[ {jobID} ] Failed to notify user: {e}")
    
@celery.task(queue='clinker')
def run_merge(job_dir):
    """
    Merges provided label files with modify_label_file.py
    :merge_files: The label files (.csv/.label) to merge.
    """
    # job_dir is the output directory (contains the label files now). Dirname should be the jobID
    jobID = os.path.basename(job_dir)

    files = glob.glob(os.path.join(job_dir, "label_files", '*'))

    # Make sure job hasn't already run (check out for SVG map)
    if os.path.exists(os.path.join(job_dir, '.loading_merge.txt')):
        with open(os.path.join(job_dir, '.loading_merge.txt'), 'r') as f:
            lines = f.readlines()
        last_line = lines[-1].strip() if lines else ""
        if last_line == "Job finished":
            print(f"[ {jobID} ] Error: Trying to run a job that has already been run.")
            raise Exception("Error: Trying to run a job that has already been run.")
        elif any("Job failed" in line for line in lines):
            print(f"[ {jobID} ] Error: Trying to run a job that has already been run.")
            raise Exception("Error: Trying to run a job that has already been run.")

    start_time = datetime.datetime.now()

    try:
        subprocess.run(['touch', os.path.join(job_dir, 'merged.label')])
        counter = 0

        for i, file in enumerate(files):
            if not os.path.getsize(file) == 0:
                subprocess.run([
                    os.path.join(gnat_script_directory, 'AcrVis', 'scripts', 'modify_label_file.py'),
                    os.path.join(job_dir, 'merged.label'),
                    '-l', file
                ], check=True)

            counter += 1

        finish_time = datetime.datetime.now()

        with open(os.path.join(job_dir, '.loading_merge.txt'), 'a') as f:
            f.write(f"Processed {counter} files in {finish_time - start_time} ms\n")
            f.write("Job finished")

        insert_time_elapsed(str(finish_time - start_time), job_dir)

    except subprocess.CalledProcessError as e:
        handle_exception(jobID, output_directory, e)
        return render_template('index.html', title="GNAT Home", error=f'Error merging files: {e}')
    
    finally:
        try:
            notify_user(job_dir, os.path.basename(job_dir))
        except Exception as e:
            print(f"[ {jobID} ] Failed to notify user: {e}")


# -------------------------------------------------------------------------------
# Email setup and functions
# -------------------------------------------------------------------------------
app.config["MAIL_SERVER"] = "localhost"
app.config["MAIL_PORT"] = 25
app.config["MAIL_USE_TLS"] = False
app.config["MAIL_USE_SSL"] = False
app.config["MAIL_DEFAULT_SENDER"] = "gnat@usask.ca"

mail = Mail(app)

def send_email(recipient, subject, body):
    msg = Message(subject, recipients=[recipient], body=body)
    mail.send(msg)

def notify_user(out_job_dir, jobID):
    # Notify the user that their job has finished (or failed) if an email was provided
    _, success = get_loading_info(out_job_dir)

    job_params = get_job_parameters(out_job_dir)

    # Check if the 'emailed' file has been created
    emailed = os.path.exists(os.path.join(out_job_dir, '.emailed'))

    if emailed:
        # Don't send two emails
        raise Exception("Email appears to have already been sent.")
    
    else:
        # Make the emailed file
        with open(os.path.join(out_job_dir, '.emailed'), 'w') as f:
            f.write('')

    # Check if the user-viewable error file exists
    err_lines = []
    err_file = os.path.join(out_job_dir, 'error.txt')
    if os.path.exists(err_file):
        with open(err_file, "r") as f:
            err_lines = f.readlines()
        err_lines = [line.strip() for line in err_lines]

    if err_lines == ["Job failed running main.sh"]:
        hidden_err_file = os.path.join(out_job_dir, '.error.txt')
        if os.path.exists(hidden_err_file):
            with open(hidden_err_file, 'r') as f:
                h_err_lines = f.readlines()
            h_err_lines = [line.strip() for line in h_err_lines]
        else:
            h_err_lines = []

        if "No PSI-BLAST matches were found." in h_err_lines:
            err_lines = ["No PSI-BLAST matches were found."]

    email = None

    if job_params:
        for line in job_params:
            if line.startswith('Email:'):
                email = line.split(': ')[1].strip()
                break

    if email:
        if success:
            subject = f"GNAT Job {jobID} Finished"
            body = f"Your GNAT job with ID {jobID} has finished successfully. You can view the results at: http://gnat.usask.ca/results/{jobID}\nJob parameters:\n" + '\n'.join(job_params)
        else:
            subject = f"GNAT Job {jobID} Failed"
            body = f"Your GNAT job with ID {jobID} has failed. You can check the job at: http://gnat.usask.ca/job?job-id={jobID}\nPlease try again. If the problem persists, email gnat@usask.ca."

            if len(err_lines) > 0:
                body += "\n\nJob failed with the following error(s):\n" + '\n'.join(err_lines)
            
            body += "\n\nJob parameters:\n" + '\n'.join(job_params)

        with app.app_context():
            send_email(email, subject, body)

# @app.route('/test_email', methods=['POST', 'GET'])
# def test_email():
#     try:
#         send_email('njt694@usask.ca', 'Test Email from Flask', 'This is a test email from Flask.')
#         return 'Email sent.'
#     except Exception as e:
#         return f'Error sending email: {e}'


# -------------------------------------------------------------------------------
# Directories that display pages that users can access
# -------------------------------------------------------------------------------
@app.route('/')
def default():
    return render_template('index.html', title='GNAT Home')    

# @app.route('/about')
# def about():
#     return render_template('about.html', title="About")

@app.route('/help')
def help():
    return render_template('help.html', title="Help")

@app.route('/out', methods=['GET', 'POST'])
def out():
    if request.method == 'GET':
        return render_template('index.html', title="GNAT Home")
    elif request.method == 'POST':
        # Check if the input is text or a file (or both)
        input_text = request.form.get('input')
        input_file = request.files.get('input-file')
        input_type = request.form.get('input-type')
        if input_text:
            if input_file:
                return render_template('index.html', title="GNAT Home",error='Both input text and input file provided.')
            else:
                if input_type == "query":
                    parsed_input = parse_file(input_text, "query", True)
                elif input_type == "psiblast":
                    parsed_input = parse_file(input_text, "psiblast", True)
                else:
                    return render_template('index.html', title="GNAT Home", error=f'Invalid input type ({input_type}). This error should never occur, please try reloading the webpage. If the error persists, please submit a bug report.')
                
        else:
            if input_file:
                parsed_input = parse_file(input_file, input_type)

            else:
                return render_template('index.html', title="GNAT Home", error='No input provided.')
        
        # Generate a job ID (consisting of MMDD + three random alphanumeric characters) that hasn't already been taken
        jobID = datetime.datetime.now().strftime("%m%d") + '_' + generate_random_string(3)
        while os.path.exists(os.path.join(output_directory, jobID)):
            jobID = datetime.datetime.now().strftime("%m%d") + '_' + generate_random_string(3)

        # Create a directory for the job
        out_job_dir = os.path.join(output_directory, jobID)
        os.mkdir(out_job_dir)

        # Use parsed_input and input_type to generate a file and error messages, if any
        if 'valid' in parsed_input.keys() and parsed_input['valid']:
            filename = generate_file(parsed_input['valid'], input_type, out_job_dir)
        else:
            return render_template('index.html', title="GNAT Home", error='No valid input provided.')

        errors = []
        if 'invalid' in parsed_input.keys() and parsed_input['invalid']:
            for error in parsed_input['invalid']:
                if input_type == 'query':
                    errors.append({"message": error['error'], "line": error['header'] + '\n' + error['line']})
                else:
                    errors.append({"message": error['error'], "line": error['line']})

        # Get and parse the label file if provided, if not, create a blank one and pass it to the pipe
        label_file = request.files.get('label-file')

        if label_file:
            parsed_label = parse_file(label_file, 'label')
                
            label_valid = parsed_label.get("valid", None)

            if label_valid is not None:
                label_filename = generate_file(parsed_label['valid'], 'label', out_job_dir)
            else:
                # Generate blank file
                label_filename = os.path.basename(out_job_dir) + '.label'
                with open(os.path.join(out_job_dir, label_filename), "w") as f:
                    f.write("")
            
            label_invalid = parsed_label.get("invalid", None)

            if label_invalid is not None:
                if not errors:
                    errors = []
                for error in parsed_label['invalid']:
                    errors.append({"message": error['error'], "line": error['line']})

        else:
            # Generate blank file
            label_filename = os.path.basename(out_job_dir) + '.label'
            with open(os.path.join(out_job_dir, label_filename), "w") as f:
                f.write("")

        index_file = request.form.get("index-file")
        index_root = '/binfo-nas1/data/Acr/label_file_db'

        if index_file == 'none':
            index_file = ''
            index_param = "None"
        elif index_file == 'defense':
            index_file = os.path.join(index_root, 'defense_finder_data_label_updated', 'defense_finder_data_label.csv.idx')
            index_param = "Bacterial Defense Systems"
        elif index_file == 'anti_crispr':
            index_file = os.path.join(index_root, 'anti_crispr_data_label_updated', 'Acr_Aca_master_sorted_080225.csv.idx')
            index_param = "Anti-CRISPR Proteins"
        elif index_file == 'combined':
            index_file = os.path.join(index_root, 'combined_data_label_updated', 'combined_data_label_sorted.csv.idx')
            index_param = "All"
        else:
            return render_template('index.html', title="GNAT Home", error=f'Invalid index file selection. This error should never occur, please submit a bug report. Selection: {index_file}')

        # Build appropriate database path based on selection
        db_selection = request.form.get('database')
        if db_selection == "viral":
            database = '/binfo-nas1/data/Acr/databases/viral_db'
        elif db_selection == "bacterial":
            database = '/binfo-nas1/data/Acr/databases/bacterial_db'
        elif db_selection == "virbac":
            database = '/binfo-nas1/data/Acr/databases/viral_bacterial_db'
        elif db_selection == "fungal":
            database = '/binfo-nas1/data/Acr/databases/fungal_db'
        elif db_selection.startswith("gtdb"):
            prefix = '/binfo-nas1/data/Acr/databases/gtdb'
            if db_selection.endswith('bac'):
                database = prefix + '/gtdb_bacterial'
            elif db_selection.endswith('arc'):
                database = prefix + '/gtdb_archaeal'
            elif db_selection.endswith('full'):
                database = prefix + '/gtdb_combined'
            else:
                return render_template('index.html', title="GNAT Home", error=f'Invalid database selection when selecting a GTDB database. This error should never occur, please submit a bug report. Selection: {db_selection}')
        elif db_selection in ["Salmonella", "Escherichia", "Staphylococcus", "Campylobacter", "Listeria", "Klebsiella", "Streptococcus", "Shigella", "Enterococcus", "Pseudomonas", "Vibrio", "Candidatus", "Acinetobacter", "Clostridioides", "Clostridia", "Bacillus", "Mycobacterium", "Enterobacter", "Lachnospiraceae", "Bacteriodales"]:
            # A genus db
            genus_db_root = '/binfo-nas1/data/Acr/databases/genera'
            database = os.path.join(genus_db_root, f"{db_selection}_db")
        else:
            return render_template('index.html', title="GNAT Home", error=f'Invalid database selection. This error should never occur, please submit a bug report. Selection: {db_selection}')

        # Make the loading info file
        with open(os.path.join(out_job_dir, '.loading_info.txt'), 'w') as f:
            f.write(f'[ {datetime.datetime.now().strftime("%H:%M:%S")} ] Job received!\n')

        # Make the job parameters file
        with open(os.path.join(out_job_dir, 'job_parameters.txt'), 'w') as f:
            input_filename = input_file.filename
            if input_filename is None or input_filename.strip() == "":
                input_filename = "None"

            info_label_filename = label_file.filename
            if info_label_filename is None or info_label_filename.strip() == "":
                info_label_filename = "None"
            
            if input_type == 'query':
                # Get query names from input file
                with open(os.path.join(out_job_dir, filename), 'r') as f2:
                    query_names = [line.strip() for line in f2.readlines() if line[0] == ">"]
                    query_names = [line.split()[0][1:] for line in query_names]
            elif input_type == 'psiblast':
                # Get unique query names from psiblast file
                with open(os.path.join(out_job_dir, filename), 'r') as f2:
                    query_names = [line.strip().split()[0] for line in f2.readlines()]
                    query_names = list(set(query_names))
            f.write(f"Query name(s): {', '.join(query_names)}\nInput File Name: {input_filename}\nDatabase: {db_selection}\nInput type: {input_type}\nE-value: {request.form.get('evalue')}\nNumber of iterations: {request.form.get('numiter')}\nLength threshold: {request.form.get('length')}\nNumber of flanking genes: {request.form.get('numflanking')}\nPID threshold: {request.form.get('pid')}\nLabel File Name: {info_label_filename}\nLabel Database: {index_param}")

            # If email was provided, add it to the job parameters
            email = request.form.get('email')
            valid_email = check_email(email)
            if valid_email:
                f.write(f"\nEmail: {email}")
            else:
                f.write("\nEmail: None")

        # Run pipeline with celery
        if input_type == 'query':
            run_pipe_query.apply_async(
                args=[
                    filename, 
                    database,
                    jobID, 
                    output_directory, 
                    input_type,
                    request.form.get('evalue'),
                    request.form.get('numiter'),
                    request.form.get('length'),
                    request.form.get('numflanking'),
                    request.form.get('pid'),
                    os.path.join(out_job_dir, label_filename),
                    index_file
                ],
                task_id=jobID
            )
        elif input_type == 'psiblast':
            run_pipe_psiblast.apply_async(
                args=[
                    filename, 
                    database,
                    jobID, 
                    output_directory, 
                    input_type,
                    request.form.get('evalue'),
                    request.form.get('numiter'),
                    request.form.get('length'),
                    request.form.get('numflanking'),
                    request.form.get('pid'),
                    os.path.join(out_job_dir, label_filename),
                    index_file
                ],
                task_id=jobID
            )
        else:
            return render_template('index.html', title="GNAT Home", error=f'Invalid input type when running pipeline: "{input_type}". This error should never occur, please submit a bug report.')

        # Wait for a bit so the job directory and loading file are created before redirecting to the loading page
        sleep(1.5)

        # Return a loading page with the job ID
        if errors:
            for error in errors:
                flash(json.dumps(error), 'error')

        flash('Reset', 'load') # Reset the loading page refresh timer
        return redirect(url_for('loading', jobID=jobID))

    else:
        return f"ERROR: Invalid request method: '{request.method}'."

@app.route('/plot', methods=["POST"])
def plot():
    # Function to create a clinker plot given the uploaded files
    fileList = request.files.getlist('files[]')

    errors = None

    if not fileList:
        return render_template('index.html', title="GNAT Home", error='No input provided.')

    if fileList is not None and len(fileList) > 0:
        if len(fileList) == 1:
            # Sometimes the filelist will have an item when nothing is uploaded, make sure the item is actually a file and not nothing
            for file in fileList:
                if file.filename == "":
                    return render_template('index.html', title="GNAT Home", error='No input provided.')
                
        elif len(fileList) >= 100:
            return render_template('index.html', title="GNAT Home", error='Too many files uploaded. Please upload fewer than 100 files.')
        
        # Verify that each genbank file has at most 50 CDS features
        for file in fileList:
            filename = file.filename
            if filename.endswith('.gbk') or filename.endswith('.gb') or filename.endswith('.gbff'):
                # Check the number of CDS features
                file_contents = file.read().decode('utf-8')      

                # Reset the file pointer
                file.seek(0)

                cds_count = count_cds_features(file_contents)

                if cds_count > 81:
                    return render_template('index.html', title="GNAT Home", error=f'File "{filename}" has too many CDS features ({cds_count}). Please only upload files with 76 or fewer CDS features (GNs with no more than 40 flanking genes on either side).')

            else:
                return render_template('index.html', title="GNAT Home", error=f'Invalid file type: {filename}. Please only upload GenBank files')

        # If we made it here, the correct number of files were uploaded with the right extensions, and they all have <=51 CDS features

        # Parse the index label file
        index_file = request.form.get("index-file")
        index_root = '/binfo-nas1/data/Acr/label_file_db'

        if index_file == 'none':
            index_file = ''
            index_param = "None"
        elif index_file == 'defense':
            index_file = os.path.join(index_root, 'defense_finder_data_label_updated', 'defense_finder_data_label.csv.idx')
            index_param = "Bacterial Defense Systems"
        elif index_file == 'anti_crispr':
            index_file = os.path.join(index_root, 'anti_crispr_data_label_updated', 'Acr_Aca_master_sorted_080225.csv.idx')
            index_param = "Anti-CRISPR Proteins"
        elif index_file == 'combined':
            index_file = os.path.join(index_root, 'combined_data_label_updated', 'combined_data_label_sorted.csv.idx')
            index_param = "All"
        else:
            return render_template('index.html', title="GNAT Home", error=f'Invalid index file selection. This error should never occur, please submit a bug report. Selection: {index_file}')

        # Generate a job ID (consisting of MMDD + three random alphanumeric characters) that hasn't already been taken
        jobID = datetime.datetime.now().strftime("%m%d") + '_' + generate_random_string(3)

        while os.path.exists(os.path.join(output_directory, jobID)):
            jobID = datetime.datetime.now().strftime("%m%d") + '_' + generate_random_string(3)
        
        # Create a directory for the job
        out_job_dir = os.path.join(output_directory, jobID)
        os.mkdir(out_job_dir)

        # Save the files to the job directory
        for file in fileList:
            file.save(os.path.join(out_job_dir, file.filename))

        # Get the label file, if one was provided
        label_file = request.files.get("gb-label-file")

        # If a label file was provided, verify its format
        if label_file:
            if not label_file.filename.endswith('.label') and not label_file.filename.endswith('.csv') and not label_file.filename.endswith('.tsv'):
                return render_template('index.html', title="GNAT Home", error='Invalid label file type. Please upload a .label/.csv/.tsv file.')
            
            parsed_label = parse_file(label_file, 'label')
                
            label_valid = parsed_label.get("valid", None)

            if label_valid is not None:
                label_filename = generate_file(parsed_label['valid'], 'label', out_job_dir)
            else:
                # Generate blank file
                label_filename = os.path.basename(out_job_dir) + '.label'
                
                with open(os.path.join(out_job_dir, label_filename), "w") as f:
                    f.write("")
            
            label_invalid = parsed_label.get("invalid", None)

            if label_invalid is not None:
                if not errors:
                    errors = []
                for error in parsed_label['invalid']:
                    errors.append({"message": error['error'], "line": error['line']})
        
        else:
            # Generate blank file
            label_filename = os.path.basename(out_job_dir) + '.label'
            with open(os.path.join(out_job_dir, label_filename), "w") as f:
                f.write("")

        # Run plotting with celery
        run_clinker.apply_async(
            args=[
                out_job_dir,
                os.path.join(out_job_dir, f"{jobID}_manual.html"),
                os.path.join(out_job_dir, label_filename),
                index_file,
            ],
            task_id=jobID
        )

        # Make a .loading file in the output directory
        with open(os.path.join(out_job_dir, '.loading_clinker.txt'), 'w') as f:
            f.write('Job retrieved. Running Clinker...')

        # Make a job parameters file in the output directory
        with open(os.path.join(out_job_dir, 'job_parameters.txt'), 'w') as f:
            f.write(f"Number of files: {len(fileList)}")

            if label_file:
                f.write(f"\nLabel file: {label_file.filename}")
            else:
                f.write("\nLabel file: None")

            f.write(f"\nLabel Database: {index_param}")

            # If email was provided, add it to the job parameters
            email = request.form.get('email')
            valid_email = check_email(email)
            if valid_email:
                f.write(f"\nEmail: {email}")
            else:
                f.write("\nEmail: None")

        # Return a loading page with the job ID
        flash('Reset', 'load') # Reset the loading page refresh timer
        return redirect(url_for('loading', jobID=jobID))

    else:
        return render_template('index.html', title="GNAT Home", error='No input provided.')

@app.route('/job')
def job():
    if request.args.get('job-id') is not None or request.args.get('job_id') is not None:
        # Get the job ID to retrieve
        if request.args.get('job-id') is not None:
            jobID = request.args.get('job-id')
        else:
            jobID = request.args.get('job_id')

        # Get a list of the completed jobs and TODO running jobs
        jobs = os.listdir(output_directory)

        if jobID in jobs:
            return loading(jobID)
        elif jobID == '':
            return render_template('job.html', error='No job ID provided.', title="Error")
        else:
            return render_template('job.html', error=f'Job ID "{jobID}" not found.', title="Error")
    else:
        return render_template('job.html', title="Job Retrieval")

@app.route('/loading/<jobID>')
def loading(jobID, errors=None):
    if errors is None:
        errors = []

    # Get any flashed errors
    flashed_messages = get_flashed_messages(with_categories=True)
    if flashed_messages:
        flashed_errors = [message[1] for message in flashed_messages if message[0] == 'error']
        if flashed_errors:
            for error in flashed_errors:
                errors.append(json.loads(error))

    job_dir = os.path.join(output_directory, jobID)
    lines, done = get_loading_info(job_dir)
    param_lines = get_job_parameters(job_dir)

    failed = any(["Job failed" == line for line in lines])

    if done:
        return redirect(url_for('results', jobID=jobID))
    elif lines:
        if param_lines:
            return render_template('loading.html', title="Loading...", jobID=jobID, loading_info=lines[::-1], job_parameters=param_lines, errors=errors, job_failed=failed)
        else:
            return render_template('loading.html', title="Loading...", jobID=jobID, loading_info=lines, errors=errors, job_failed=failed)
    else:
        errors.append({"message": "Job ID not found or loading information unavailable. If you recently submitted the job, try refreshing the page shortly.", "line": ""})
        return render_template('loading.html', jobID=jobID, loading_info=lines, title="Error", errors=errors, job_failed=failed)

@app.route('/results/<jobID>')
def results(jobID):
    job_dir = os.path.join(output_directory, jobID)

    has_dashboard = False
    svg_map_path = os.path.join(job_dir, f'.{jobID}_svg_map.txt')
    if os.path.exists(svg_map_path) and os.path.getsize(svg_map_path) > 0:
        has_dashboard = True

    return render_template('output.html', title=f"{jobID} Output", tree=make_tree(job_dir), dashboard=has_dashboard)

@app.route('/merge', methods=["POST"])
def merge():
    """
    Merge label files with modify_label_file.py -l
    """
    MAX_SIZE = 5 * 1024 ** 3

    # Function to create a clinker plot given the uploaded files
    fileList = request.files.getlist('labelFiles[]')

    errors = None

    if not fileList:
        return render_template('index.html', title="GNAT Home", error='No input provided.')

    if fileList is not None and len(fileList) > 0:
        if len(fileList) == 1:
            # Sometimes the filelist will have an item when nothing is uploaded, make sure the item is actually a file and not nothing
            for file in fileList:
                if file.filename == "":
                    return render_template('index.html', title="GNAT Home", error='No input provided.')
                
        # elif len(fileList) > 10:
        #     return render_template('index.html', title="GNAT Home", error='Too many files uploaded. Please upload fewer than 10 label files.')
        
        # Verify that each file has the right extension (and isn't called merged.label)
        counter = 0
        total_size = 0
        filenames = []
        for file in fileList:
            filename = file.filename
            if filename.endswith('.label') or filename.endswith('.csv'):
                if filename == 'merged.label':
                    filenames.append(f'merged_{counter}.label')
                    counter += 1
                else:
                    filenames.append(filename)

            else:
                return render_template('index.html', title="GNAT Home", error=f'Invalid file type: {filename}. Please only upload label files')

            file.seek(0,2)
            total_size += file.tell()
            file.seek(0)

            if total_size > MAX_SIZE:
                return render_template('index.html', title="GNAT Home", error=f"Cannot merge more than 5 GiB of label files. Please upload less than 5 GiB.")


        # Generate a job ID (consisting of MMDD + three random alphanumeric characters) that hasn't already been taken
        jobID = datetime.datetime.now().strftime("%m%d") + '_' + generate_random_string(3)

        while os.path.exists(os.path.join(output_directory, jobID)):
            jobID = datetime.datetime.now().strftime("%m%d") + '_' + generate_random_string(3)
        
        # Create a directory for the job
        out_job_dir = os.path.join(output_directory, jobID)
        os.mkdir(out_job_dir)
        os.mkdir(os.path.join(out_job_dir, 'label_files'))

        # Save the files to the job directory
        for i, file in enumerate(fileList):
            # Verify the file contents

            parsed_label = parse_file(file, 'label')

            label_valid = parsed_label.get('valid', None)

            if label_valid is not None:
                label_filename = generate_file(parsed_label['valid'], 'label', out_job_dir, os.path.join('label_files', filenames[i]))

            else:
                # Generate a blank 'invalid' file
                with open(os.path.join(os.path.basename(out_job_dir), 'label_files', f'invalid_{filenames[i]}')) as f:
                    f.write("")
            
            label_invalid = parsed_label.get('invalid', None)

            if label_invalid is not None:
                if not errors:
                    errors = []

                for error in parsed_label['invalid']:
                    errors.append({'message': error['error'], 'line': error['line']})

        # Make a .loading file in the output directory
        with open(os.path.join(out_job_dir, '.loading_merge.txt'), 'w') as f:
            f.write('Job retrieved. Merging files...')

        run_merge.apply_async(
                args=[
                    out_job_dir
                    ],
                task_id=jobID
            )


        # Make a job parameters file in the output directory
        with open(os.path.join(out_job_dir, 'job_parameters.txt'), 'w') as f:
            f.write(f"Number of files: {len(fileList)}")

            # If email was provided, add it to the job parameters
            email = request.form.get('email')
            valid_email = check_email(email)
            if valid_email:
                f.write(f"\nEmail: {email}")
            else:
                f.write("\nEmail: None")

        # Return a loading page with the job ID
        flash('Reset', 'load') # Reset the loading page refresh timer
        return redirect(url_for('loading', jobID=jobID))

    else:
        return render_template('index.html', title="GNAT Home", error='No input provided.')

@app.route('/plot_gn', methods=["POST"])
def plot_gn():
    """
    Plot a single GN to adjust the borders.
    """
    gbfile = request.files.get('gbfile')

    if not gbfile or gbfile.filename == '':
        return "<p style='color: red;'>No GenBank file provided.</p>"
    
    # Verify file extension
    filename = gbfile.filename
    if filename.endswith('.gb') or filename.endswith('.gbff') or filename.endswith('.gbk'):
        tmp_tag = generate_random_string(10)
        tmp_filename = os.path.join(os.sep, 'u1', 'output', f'clinker_{tmp_tag}.html')
        tmp_gb = os.path.join(os.sep, 'u1','output', f'gb_{tmp_tag}.gb')

        while os.path.exists(tmp_filename) or os.path.exists(tmp_gb):
            tmp_tag = generate_random_string(10)
            tmp_filename = os.path.join(os.sep, 'u1', 'output', f'clinker_{tmp_tag}.html')
            tmp_gb = os.path.join(os.sep, 'u1','output',f'gb_{tmp_tag}.gb')

        gbfile.save(tmp_gb)

        # Generate the clinker plot
        subprocess.run([
            os.path.join(script_directory, 'clinker', 'main.py'),
            tmp_gb,
            '-p', tmp_filename
        ])

        with open(tmp_filename, 'r') as f:
            html = f.read()

        os.remove(tmp_filename)
        os.remove(tmp_gb)

        return html
    else:
        return "<p style='color: red;'>Please ensure a valid GenBank file is provided (.gb, .gbff, or .gbk).</p>"

@app.route('/update_gb', methods=['POST'])
def update_gb():
    gbfile = request.files['gbfile']
    plot_data_json = request.form.get('plotData')

    if not gbfile or not plot_data_json:
        return "Missing input", 400
    
    plot_data = json.loads(plot_data_json)

    with TemporaryDirectory(dir=output_directory) as tmpdir:
        gb_path = os.path.join(tmpdir, 'original_gb')
        out_path = os.path.join(tmpdir, 'trimmed.gb')

        gbfile.save(gb_path)

        update_genbank_file(gb_path, out_path, plot_data)

        # Read outfile into memory so it doesn't get cleaned up before it's downloaded
        with open(out_path, 'rb') as f:
            file_data = BytesIO(f.read())

        return send_file(
            file_data,
            as_attachment=True, 
            download_name='updated.gb',
            mimetype='application/octet-stream'
            )

@app.route('/report_help')
def report_help():
    return render_template('summary_readme.html', title="Report Help")

# @app.route('/old-demo')
# def old_demo():
#     return render_template('output_old_copy.html', title="Old Output", tree=make_tree_deprecated(os.path.join(output_directory, 'acrvis_out_112391651')))

# @app.route('/same-demo-old')
# def same_demo_old():
#     return render_template('output_old_copy.html', title="Old Output Ik5", tree=make_tree_deprecated(os.path.join(output_directory, "0421_Ik5")))

# @app.route('/new-demo')
# def new_demo():
#     return render_template('output_demo.html', title="Output", tree=make_tree(os.path.join(output_directory, '0421_Ik5')))

# @app.route('/nolen')
# def hello_world():
#     return '<h1>Nolen says \'Hello, world!\'</h1>'

# @app.route('/test')
# def test():
#     app.logger.debug('Debugging')
#     return 'Test'
    #return render_template('test.html')

# @app.route('/user-evaluation')
# def user_evaluation():
#     rand_number = rand.random()
#     a_trials = [file for file in os.listdir(os.path.join('static', 'images', 'old_version_trials')) if file.endswith('.png')]
#     b_trials = [file for file in os.listdir(os.path.join('static', 'images', 'new_version_trials')) if file.endswith('.png')]

#     a_trials = [(os.path.join('static', 'images', 'old_version_trials', file), int(file.split('_')[0][7:])) for file in a_trials]
#     b_trials = [(os.path.join('static', 'images', 'new_version_trials', file), int(file.split('_')[0][7:])) for file in b_trials]

#     rand.shuffle(a_trials)
#     rand.shuffle(b_trials)

#     if rand_number < 0.5:
#         return render_template(
#             'user_eval.html', 
#             title="User Evaluation", 
#             old_first=False,
#             a_trials=a_trials,
#             b_trials=b_trials
#             )
#     else:
#         return render_template(
#             'user_eval.html', 
#             title="User Evaluation", 
#             old_first=True,
#             a_trials=a_trials,
#             b_trials=b_trials
#             ) 
    
# @app.route('/get_content/<version>')
# def get_content(version):
#     if version == "A":
#         content = render_template('output_old.html', title="Old Output", tree=make_tree_deprecated(os.path.join(output_directory, 'acrvis_out_112391651')))
#     elif version == "B":
#         content = render_template('output_demo.html', title="Output", tree=make_tree(os.path.join(output_directory, '0421_Ik5')))
#     else:
#         content = f"Invalid version: {version}"
#     return json.dumps({"content": content})

# @app.route('/save_evaluation', methods=['POST'])
# def save_evaluation():
#     data = request.json

#     existing_data = {}

#     try:
#         with open('evaluations.json', 'r') as f:
#             existing_data = json.load(f)
#     except FileNotFoundError:
#         pass

#     for key in data.keys():
#         if key in existing_data:
#             existing_data[key].append(data[key])
#         else:
#             existing_data[key] = [data[key]]

#     with open('evaluations.json', 'w') as f:
#         json.dump(existing_data, f)
        
#     return 'Evaluation saved.'

# -------------------------------------------------------------------------------
# Paths that don't display pages
# -------------------------------------------------------------------------------
@app.route('/read_file')
def read_file():
    file_path = request.args.get('path')
    if file_path:
        path = os.path.abspath(os.path.join(os.path.join(output_directory, file_path)))
        if os.path.commonprefix([path, output_directory]) != output_directory:
            return 'ERROR: Invalid path.'
        else:
            file_size = os.path.getsize(path)

            if file_size > 250 * 1024 * 1024:
                return '<p>This file is too large to display in the browser (>250 MB). Please download it instead.</p>'

            # Check for dashboard loading (<img> element needs binary)
            if file_path.endswith('.png'):
                return send_file(path, mimetype='image/png')

            with open(path, 'r') as f:
                contents = f.read()

        # If file isn't an html file, wrap each line of the file in a <p> element
        if not (file_path.endswith('.html') or file_path.endswith('.svg') or file_path.endswith('_svg_map.txt')):
            contents = '<style>.textp { margin: 0; padding: 0; white-space: pre-wrap; word-wrap: break-word; }</style><p class="textp">' + contents.replace('\n', '</p><p class=textp>') + '</p>'

        return contents

    else:
        return '<!DOCTYPE html><html lang="en"><head><title>404 Not Found</title></head><body><h1>Not Found</h1><p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p></body></html>'

@app.route('/download_file')
def download_file():
    file_path = request.args.get('path')
    if file_path:
        path = os.path.abspath(os.path.join(os.path.join(output_directory, file_path)))
        if os.path.commonprefix([path, output_directory]) != output_directory:
            return 'ERROR: Invalid path.'
        else:
            with open(path, 'r') as f:
                contents = f.read()

        return contents

    else:
        return '<!DOCTYPE html><html lang="en"><head><title>404 Not Found</title></head><body><h1>Not Found</h1><p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p></body></html>'

@app.route('/download_directory')
def download_directory():
    job_id = request.args.get('jobID')
    if job_id:
        dir_path = os.path.join(output_directory, job_id)
        dir_path = os.path.abspath(dir_path)
        if os.path.commonprefix([dir_path, output_directory]) != output_directory:
            return 'ERROR: Invalid path.'
        else:
            temp_dir = tempfile.mkdtemp()

            # Create a compressed archive of the directory
            archive_path = os.path.join(temp_dir, 'archive.zip')
            shutil.make_archive(archive_path[:-4], 'zip', dir_path)

            return send_file(archive_path, as_attachment=True)
    else:
        return '<!DOCTYPE html><html lang="en"><head><title>404 Not Found</title></head><body><h1>Not Found</h1><p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p></body></html>'

def ensure_favourites_exists(jobpath):
    # Creates hidden favourites file if it doesn't exist
    path = os.path.abspath(os.path.join(output_directory, jobpath))
    if os.path.commonprefix([path, output_directory]) != output_directory:
        return 'ERROR: Invalid path.'
    else:
        # Create the file if it doesn't exist
        favourite_file_path = os.path.join(path, '.favourites.json')
        if not os.path.exists(favourite_file_path):
            with open(favourite_file_path, 'w') as f:
                json.dump([], f)
    return favourite_file_path


@app.route('/save_favourites', methods=['POST'])
def save_favourites():
    favourites = request.json
    jobpath = request.args.get('jobpath')

    if jobpath:
        if jobpath == demo_job:
            # Don't save changes to the demo path
            return "Not saved."

        favourite_file_path = ensure_favourites_exists(jobpath)
        if favourite_file_path == "ERROR: Invalid path.":
            return favourite_file_path
        else:
            # Load the current favourites
            with open(favourite_file_path, 'r') as f:
                current_favourites = json.load(f)

            # Replace the current favourites with the new ones
            current_favourites = sorted(list(set(favourites)))
            
            with open(favourite_file_path, 'w') as f:
                json.dump(current_favourites, f)

            return 'Favourites saved.', 200
        
    else:
        return '<!DOCTYPE html><html lang="en"><head><title>404 Not Found</title></head><body><h1>Not Found</h1><p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p></body></html>'
    
@app.route('/get_favourites')
def get_favourites():
    jobpath = request.args.get('jobpath')
    if jobpath:
        favourite_file_path = ensure_favourites_exists(jobpath)
        if favourite_file_path == "ERROR: Invalid path.":
            return favourite_file_path
        else:
            with open(favourite_file_path, 'r') as f:
                favourites = json.load(f)
            return json.dumps(favourites)
    else:
        return '<!DOCTYPE html><html lang="en"><head><title>404 Not Found</title></head><body><h1>Not Found</h1><p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p></body></html>'

# -------------------------------------------------------------------------------
# Run the app
# -------------------------------------------------------------------------------
if __name__ == "__main__":
    app.run()
