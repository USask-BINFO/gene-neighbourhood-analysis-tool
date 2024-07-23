import os
import string
import random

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

        tree['children'] = sorted(html_files, key=lambda k: k['name']) + sorted(directories, key=lambda k: k['name']) + sorted(files, key=lambda k: k['name'])  # Sort directories above files (both alphabetically)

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