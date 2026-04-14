import os


def show_tree_project(main_rute):
    # ignore
    ignored_folders = {'.vs', 'venv', '__pycache__', '.git', '.pytest_cache', '.gitignore'}
    print(f"\n Project structure: {os.path.basename(os.path.abspath(main_rute))} ---\n")
    
    for root, folders, files in os.walk(main_rute):
        # filter ignored folders
        folders[:] = [d for d in folders if d not in ignored_folders]
        
        # calculate the level of indentation
        level = root.replace(main_rute, '').count(os.sep)
        indent = ' ' * 4 * level
        
        # showing the actual folder
        folder_name = os.path.basename(root)
        if folder_name == '':
            folder_name = root
        print(f"{indent} {folder_name}/")
        
        # show the files in the folder
        sub_indent = ' ' * 4 * (level + 1)
        for file_name in files:
            # we dont show the main script of show_tree_project so as not to clutter things up
            if file_name != 'show_tree_project.py':
                print(f"{sub_indent} {file_name}")
                
if __name__ == "__main__":
    # the '.' means will start from the current directory where the file saved is located
    show_tree_project('.')
    print("\n---------------------------------")