# -*- coding: utf-8 -*-
import os
import sys

def replace_in_files():
    # Chemin absolu du projet
    project_path = os.path.dirname(os.path.abspath(__file__))
    
    # Paramètres de remplacement
    target = "CommandeItem"
    replacement = "CommandeItem"
    
    # Compteur de modifications
    modified_files = 0
    
    print(f"Recherche dans le projet : {project_path}")
    
    try:
        for root, dirs, files in os.walk(project_path):
            # Ignorer le dossier migrations et l'environnement virtuel
            if "migrations" in root or "env" in root:
                continue
                
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        # Lecture du fichier avec gestion de l'encodage
                        with open(file_path, "r", encoding="utf-8") as f:
                            content = f.read()
                            
                        if target in content:
                            # Sauvegarde de l'ancien contenu
                            backup_path = file_path + ".bak"
                            with open(backup_path, "w", encoding="utf-8") as f:
                                f.write(content)
                                
                            # Remplacement et écriture
                            new_content = content.replace(target, replacement)
                            with open(file_path, "w", encoding="utf-8") as f:
                                f.write(new_content)
                                
                            modified_files += 1
                            print(f"[MODIFIÉ] {file_path}")
                            
                    except Exception as e:
                        print(f"[ERREUR] Impossible de traiter {file_path}: {str(e)}")
                        
        print(f"\nOpération terminée. {modified_files} fichiers modifiés.")
        print("Des sauvegardes (.bak) ont été créées pour chaque fichier modifié.")
        
    except Exception as e:
        print(f"Erreur générale : {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    replace_in_files() 