import json
import os
import subprocess
from datetime import datetime

FILE_NAME = "haus_zwilling.json"
DATE_TIME_FORMAT_API = "%Y%m%dT%H%M"

# ==============================
# I. CORE: Laden & Speichern
# ==============================

def load_data(file_path):
    """Liest die JSON-Datei ein."""
    if not os.path.exists(file_path):
        print(f"⚠️ Datei '{file_path}' nicht gefunden. Erstelle leere Grundstruktur.")
        return {
            "project_id": "H999", "project_name": "Neues_Projekt",
            "date_created": datetime.now().strftime("%Y-%m-%d"),
            "components": [], "sensors": [], "maintenance_log": []
        }
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            data = json.load(file)
            print(f"✅ Daten von '{file_path}' geladen.")
            return data
    except json.JSONDecodeError as e:
        print(f"❌ Fehler beim Parsen der JSON-Datei: {e}")
        return None

def save_data(data, file_path):
    """Speichert die aktualisierten Daten in der Datei (formatiert)."""
    if data is None:
        return
    with open(file_path, 'w', encoding='utf-8') as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    print(f"\n💾 Daten wurden erfolgreich in '{file_path}' gespeichert.")

# ==============================
# II. READ: Lesen & Filtern
# ==============================

def display_all_data_recursive(data, indent=0, key_name="ROOT"):
    """Traversiert rekursiv durch verschachtelte Dictionaries und Listen."""
    indent_str = '  ' * indent
    
    if isinstance(data, dict):
        if key_name != "ROOT":
            print(f"{indent_str}📁 {key_name}:")
        for key, value in data.items():
            display_all_data_recursive(value, indent + 1, key)

    elif isinstance(data, list):
        if key_name:
            print(f"{indent_str}📜 {key_name} (Liste mit {len(data)} Einträgen):")
        for index, item in enumerate(data):
            print(f"{indent_str}  - Eintrag #{index}:")
            display_all_data_recursive(item, indent + 2, None)

    elif key_name is not None: 
        value = data
        if key_name in ["task", "description", "responsible"]:
             print(f"{indent_str}- **{key_name}**: {value}")
        else:
             print(f"{indent_str}- {key_name}: {value}")


def display_scheduled_tasks(data, show_interactive_menu=True):
    """Filtert und zeigt alle geplanten Wartungsaufgaben (Vergangenheit & Zukunft) an."""
    maintenance_log = data.get('maintenance_log', [])
    scheduled_tasks = []
    
    print("\n" + "="*50)
    print("  ALLE GEPLANTEN WARTUNGSARBEITEN (Vergangenheit & Zukunft)") 
    print("  (Fehlerhafte Termine werden zur Korrektur aufgefordert)")
    print("="*50)

    if not maintenance_log:
        print("Es sind keine Wartungsprotokolle in der Datei enthalten.")
        return []

    # HILFSAUSGABE: Zeigt alle gefundenen Status-Werte an
    all_statuses = set(entry.get('status', 'KEIN_STATUS').strip() for entry in maintenance_log)
    print(f"ℹ️ Gefundene Status-Werte in der Log-Datei: {all_statuses}")
    print("-" * 50)


    # Filtern der Einträge
    for i, entry in enumerate(maintenance_log): 
        
        # Prüfung auf "scheduled" ist robust: .strip() + .lower()
        is_scheduled = entry.get('status', '').strip().lower() == 'scheduled' 
        has_due_date = 'due_date' in entry
        
        if is_scheduled and has_due_date:
            current_entry = maintenance_log[i]
            due_date_dt = None
            
            # 1. Datum prüfen und Korrektur erzwingen, falls Fehler
            try:
                due_date_dt = datetime.strptime(current_entry['due_date'], DATE_TIME_FORMAT_API)
            
            except ValueError:
                # Korrekturfunktion aufrufen
                # Die Korrektur ändert 'data' direkt
                data = handle_invalid_due_date(data, i, current_entry) 
                current_entry = data['maintenance_log'][i] 
                
                # Erneuter Versuch, das Datum nach der Korrektur zu lesen
                try:
                    due_date_dt = datetime.strptime(current_entry['due_date'], DATE_TIME_FORMAT_API)
                except ValueError:
                    # Korrektur fehlgeschlagen oder abgelehnt -> überspringen
                    continue 

            # 2. Termin hinzufügen: Wenn due_date_dt GÜLTIG ist
            if due_date_dt is not None:
                scheduled_tasks.append(current_entry)
    
    # Ausgabe und Nummerierung
    if scheduled_tasks:
        print(f"({len(scheduled_tasks)} Aufgaben gefunden.)")
        for i, task in enumerate(scheduled_tasks, 1):
            # Status (Vergangenheit oder Zukunft)
            date_dt = datetime.strptime(task['due_date'], DATE_TIME_FORMAT_API)
            date_status = "✅ ZUKÜNFTIG" if date_dt > datetime.now() else "🕒 VERGANGEN"
            
            formatted_date = date_dt.strftime("%d.%m.%Y um %H:%M Uhr")
            link = task.get('document_link', 'Kein Link hinterlegt') 
            
            print(f"\n[{i}] Bauteil ID: {task.get('component_id', 'N/A')}")
            print(f"    Status: {date_status}")
            print(f"    **Aufgabe:** {task.get('task', 'N/A')}")
            print(f"    Fällig am: {formatted_date}")
            print(f"    Dokument: {link}")
        print("="*50)
        
        if show_interactive_menu:
            open_document_link(scheduled_tasks)
        
        return scheduled_tasks
    else:
        print("Keine Wartungsaufgaben mit Status 'Scheduled' gefunden.")
        print("="*50)
        return []

def open_document_link(scheduled_tasks):
    """Öffnet den ausgewählten Link mit dem 'open'-Befehl."""
    while True:
        try:
            choice = input("\nDokument öffnen (Nummer eingeben) oder [ENTER] zurück zum Menü: ")
            if not choice: break
            
            task_index = int(choice) - 1
            if 0 <= task_index < len(scheduled_tasks):
                link = scheduled_tasks[task_index].get('document_link')
                if link and link != 'Kein Link hinterlegt':
                    print(f"🚀 Versuche, {link} zu öffnen...")
                    subprocess.run(["open", link], check=True)
                    break
                else:
                    print("Diese Aufgabe hat keinen gültigen Dokumenten-Link.")
            else:
                print("Ungültige Nummer.")
        except ValueError:
            print("Ungültige Eingabe. Bitte geben Sie eine Nummer ein.")
        except subprocess.CalledProcessError:
            print(f"❌ Systemfehler beim Öffnen (Code 1). Pfad/URL ungültig?")
            break

# ----------------------------------------------------
# READ/FILTER-LOGIK FÜR GESCHOSSE
# ----------------------------------------------------

def get_levels(data):
    """Gibt eine sortierte Liste aller eindeutigen Ebenen (Levels) zurück."""
    return sorted(list(set(c.get('level') for c in data.get('components', []) if c.get('level'))))

def display_components_by_level(data):
    """Filtert und zeigt Komponenten nach Geschoss/Ebene an und ermöglicht deren Bearbeitung."""
    levels = get_levels(data)
    if not levels:
        print("⚠️ Keine Komponenten oder Ebenen (Levels) in den Daten gefunden.")
        return data

    print("\n--- Verfügbare Geschosse/Ebenen ---")
    for i, level in enumerate(levels, 1):
        print(f"[{i}] {level}")
    print("-----------------------------------")

    try:
        choice = input("Wählen Sie die Nummer des Geschosses oder [ENTER] zurück zum Menü: ")
        if not choice:
            return data
        
        selected_level = levels[int(choice) - 1]
    except (ValueError, IndexError):
        print("Ungültige Auswahl.")
        return data

    filtered_components = []
    
    print(f"\n--- Komponenten im Geschoss '{selected_level}' ---")
    for i, component in enumerate(data.get('components', [])): 
        if component.get('level') == selected_level:
            filtered_components.append((component, i)) 
            
            local_num = len(filtered_components)
            print(f"\n[{local_num}] ID: {component.get('id', 'N/A')}, Typ: {component.get('type', 'N/A')}")
            print(f"    Name: {component.get('name', 'N/A')}")
            
            # Zeigt Properties sauber an
            for key, value in component.get('properties', {}).items():
                print(f"    - {key}: {value}")
            
    print("-------------------------------------------------------")

    if filtered_components:
        return manage_filtered_components(data, filtered_components)
        
    print("Keine Komponenten in diesem Geschoss gefunden.")
    return data 

def manage_filtered_components(data, filtered_components):
    """Untermenü für CRUD-Operationen auf der gefilterten Komponentenliste."""
    
    while True:
        print("\n--- Bearbeitungskomponenten (im aktuellen Geschoss) ---")
        print("Wählen Sie eine Option:")
        print("U: Komponente Ändern (Update)")
        print("D: Komponente Löschen (Delete)")
        print("B: Zurück zum Geschoss-Menü")
        
        choice = input("Ihre Wahl: ").upper()
        
        if choice == 'B':
            return data
        
        if choice in ['U', 'D']:
            try:
                comp_num = int(input("Geben Sie die Nummer der Komponente [1..N] ein, die Sie bearbeiten möchten: "))
                if 1 <= comp_num <= len(filtered_components):
                    component, original_index = filtered_components[comp_num - 1] 
                    
                    if choice == 'U':
                        # Ruft das detaillierte Untermenü auf (mit P-Option)
                        data = modify_component_details(data, component, original_index) 
                        # Nach der Änderung neu filtern/anzeigen (rekursiver Aufruf)
                        return display_components_by_level(data) 
                    elif choice == 'D':
                        data = delete_component_by_index(data, original_index)
                        print(f"✅ Komponente gelöscht. Zurück zum Hauptmenü.")
                        return data 
                else:
                    print("Ungültige Nummer.")
            except ValueError:
                print("Ungültige Eingabe.")
        else:
            print("Ungültige Wahl.")


# ==============================
# III. CREATE: Hinzufügen & Korrekturlogik
# ==============================

def handle_invalid_due_date(data, index, entry):
    """Erzwingt die Korrektur eines ungültigen due_date-Eintrags im maintenance_log."""
    
    comp_id = entry.get('component_id', 'N/A')
    task = entry.get('task', 'N/A')
    invalid_date = entry.get('due_date')
    
    print(f"\n🛑 KORREKTUR ERFORDERLICH: Ungültiges Datum für ID {comp_id} (Aufgabe: '{task}').")
    print(f"   Aktueller ungültiger Wert: '{invalid_date}'.")
    print(f"   Erwartetes Format: YYYYMMDDTHHMM (z.B. 20260115T1000).")

    while True:
        choice = input("Möchten Sie den Eintrag JETZT korrigieren (J/N)? ").upper()
        
        if choice == 'N':
            print("❌ Eintrag wird NICHT korrigiert und übersprungen.")
            return data

        if choice == 'J':
            new_date_str = input("   Neues Fälligkeitsdatum (YYYY-MM-DD): ")
            new_time_str = input("   Neue Uhrzeit (HH:MM): ")
            
            try:
                dt_obj = datetime.strptime(f"{new_date_str} {new_time_str}", "%Y-%m-%d %H:%M")
                due_date_formatted = dt_obj.strftime(DATE_TIME_FORMAT_API)
                
                data['maintenance_log'][index]['due_date'] = due_date_formatted
                
                print(f"✅ Eintrag erfolgreich korrigiert zu '{due_date_formatted}'.")
                return data
            
            except ValueError:
                print("⚠️ Fehler: Ungültiges Datums- oder Zeitformat bei der Eingabe. Bitte erneut versuchen.")
        else:
            print("Ungültige Wahl.")

def get_due_date():
    """Hilfsfunktion zur Abfrage von Fälligkeitsdatum und -zeit."""
    print("\n=> Termin für geplante Arbeit:")
    date_str = input("   Fälligkeitsdatum (YYYY-MM-DD, z.B. 2026-01-15): ")
    time_str = input("   Uhrzeit (HH:MM, z.B. 10:00): ")
    
    try:
        dt_obj = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        due_date_formatted = dt_obj.strftime(DATE_TIME_FORMAT_API)
        print(f"  -> Termin '{due_date_formatted}' hinterlegt.")
        return due_date_formatted
    except ValueError:
        print("⚠️ Ungültiges Datums- oder Zeitformat. Termin wird nicht hinzugefügt.")
        return None

def add_new_component(data):
    """Fügt eine neue Komponente hinzu."""
    print("\n--- Neue Komponente hinzufügen ---")
    comp_id = input("Komponenten-ID (z.B. A104): ")
    comp_type = input("Typ (z.B. IfcWindow, IfcBeam): ")
    comp_name = input("Name/Bezeichnung: ")
    comp_level = input("Ebene (z.B. EG, OG1): ")
    material = input("Material (als initiale Property): ")
    u_value = input("U-Wert (als initiale Property, Zahl): ")
    
    new_component = {
        "id": comp_id,
        "type": comp_type,
        "name": comp_name,
        "level": comp_level,
        "properties": {"material": material, "u_value": float(u_value) if u_value.replace('.', '', 1).isdigit() else "N/A"},
        "geometry": {"description": "Details fehlen, manuell in JSON ergänzen."}
    }
    
    data.setdefault('components', []).append(new_component)
    print(f"✅ Komponente '{comp_name}' hinzugefügt.")
    return data

def add_maintenance_log(data):
    """Fügt einen neuen Wartungseintrag hinzu."""
    print("\n--- Neuen Wartungseintrag hinzufügen ---")
    comp_id = input("Komponenten-ID (betroffen, z.B. A102): ")
    task = input("Ausgeführte/Geplante Wartungsarbeit: ")
    responsible = input("Verantwortliche Person/Firma: ")
    status = input("Status (z.B. Scheduled, Completed): ")
    
    new_log = {
        "timestamp": datetime.now().isoformat(),
        "component_id": comp_id,
        "task": task,
        "responsible": responsible,
        "status": status
    }
    
    if status.lower().strip() == 'scheduled': # Robuste Prüfung
        due_date = get_due_date()
        if due_date:
            new_log["due_date"] = due_date
    
    document_link = input("\n=> Link zum Wartungsvertrag/PDF (optional, URL oder Pfad): ")
    if document_link:
        new_log["document_link"] = document_link
        print("  -> Dokumenten-Link hinzugefügt.")
    
    data.setdefault('maintenance_log', []).append(new_log)
    print(f"✅ Wartungseintrag für '{comp_id}' hinzugefügt.")
    return data

# ==============================
# IV. UPDATE & DELETE
# ==============================

def manage_component_properties(data, component, original_index):
    """Ermöglicht das Hinzufügen, Ändern und Löschen dynamischer Properties."""
    
    properties = component.setdefault('properties', {})
    comp_id = component['id']

    while True:
        print(f"\n--- Properties Management für Komponente {comp_id} ---")
        print("Aktuelle Properties:")
        
        if not properties:
            print("  (Keine Properties vorhanden)")
        else:
            for i, (key, value) in enumerate(properties.items(), 1):
                print(f"  [{i}] {key}: {value}")
        
        print("\nOptionen:")
        print("A: Property Hinzufügen (Add)")
        print("U: Property Ändern (Update)")
        print("D: Property Löschen (Delete)")
        print("B: Zurück zur Komponentenbearbeitung")
        
        choice = input("Ihre Wahl: ").upper()

        if choice == 'B':
            break

        elif choice == 'A':
            new_key = input("Name der neuen Property: ")
            new_value = input(f"Wert für '{new_key}': ")
            properties[new_key] = new_value
            print(f"✅ Property '{new_key}' hinzugefügt.")

        elif choice in ['U', 'D']:
            if not properties:
                print("⚠️ Keine Properties zum Ändern/Löschen vorhanden.")
                continue

            try:
                property_keys = list(properties.keys())
                prop_num = int(input(f"Nummer der zu {'ändernden' if choice == 'U' else 'löschenden'} Property [1..{len(property_keys)}]: "))
                selected_key = property_keys[prop_num - 1]
                
                if choice == 'U':
                    new_value = input(f"Neuer Wert für '{selected_key}' (aktuell: {properties[selected_key]}): ")
                    try:
                        properties[selected_key] = float(new_value) if new_value.replace('.', '', 1).isdigit() else new_value
                    except ValueError:
                        properties[selected_key] = new_value
                    print(f"✅ Property '{selected_key}' geändert.")
                    
                elif choice == 'D':
                    del properties[selected_key]
                    print(f"✅ Property '{selected_key}' gelöscht.")

            except (ValueError, IndexError):
                print("Ungültige Nummer.")
            except Exception as e:
                 print(f"❌ Fehler bei der Bearbeitung: {e}")
        else:
            print("Ungültige Wahl.")
            
        component['properties'] = properties
        data['components'][original_index] = component 

    return data

def modify_component_details(data, component, index):
    """Ermöglicht die Änderung der fixen Felder und die Verwaltung der Properties."""
    print(f"\n--- Ändere Komponente ID: {component.get('id')} ---")
    
    keys = {'1': 'type', '2': 'name', '3': 'level'}
    
    while True:
        # Menü-Ausgabe
        print("\nVerfügbare Felder/Bereiche zum Ändern:")
        print(f"[1] type: {component.get('type')}")
        print(f"[2] name: {component.get('name')}")
        print(f"[3] level: {component.get('level')}")
        print("[P] Properties Hinzufügen/Ändern/Löschen (dynamische Felder)")
        print("[B] Zurück zum Geschoss-Menü")

        choice = input("Ihre Wahl: ").upper()

        if choice == 'B':
            return data 
        
        if choice == 'P':
            # Delegiert die Verwaltung der Properties an die dedizierte Funktion
            data = manage_component_properties(data, component, index)
            # Lokale Komponente aktualisieren, da sie im Sub-Menü geändert wurde
            component = data['components'][index] 
            continue 

        if choice in keys:
            field_name = keys[choice]
            new_value = input(f"Neuer Wert für '{field_name}' (aktuell: {component.get(field_name)}): ")

            component[field_name] = new_value
            data['components'][index] = component
            print(f"✅ Feld '{field_name}' von Komponente '{component['id']}' erfolgreich geändert.")
            
        else:
            print("Ungültige Auswahl.")

def find_maintenance_entry(data):
    """Sucht nach einem Wartungseintrag anhand von ID und Aufgabe."""
    comp_id = input("ID des Bauteils (z.B. A102): ")
    task_keyword = input("Stichwort aus der Aufgabe: ")
    
    results = [
        (i, log) for i, log in enumerate(data.get('maintenance_log', [])) 
        if log.get('component_id') == comp_id and task_keyword.lower() in log.get('task', '').lower()
    ]
    
    if not results:
        print("⚠️ Kein passender Wartungseintrag gefunden.")
        return None, None
        
    print("\nGefundene Einträge:")
    for i, (index, log) in enumerate(results):
        print(f"[{i+1}] Index im Log: {index}, Aufgabe: {log.get('task')}, Status: {log.get('status')}")
    
    try:
        choice = int(input("Wählen Sie die Nummer des Eintrags, den Sie bearbeiten möchten: "))
        if 1 <= choice <= len(results):
            return results[choice-1]
    except ValueError:
        pass
    
    print("Ungültige Auswahl.")
    return None, None

def modify_maintenance_log(data):
    """Ändert einen bestehenden Wartungseintrag."""
    log_index, old_log = find_maintenance_entry(data)
    
    if old_log is None: return data

    print("\n--- Ändere Wartungseintrag ---")
    print("Welches Feld möchten Sie ändern?")
    print("1: Aufgabe (task)")
    print("2: Status (status)")
    print("3: Verantwortlicher (responsible)")
    print("4: Termin/Fälligkeitsdatum (due_date)")
    print("5: Dokumenten-Link (document_link)")
    choice = input("Ihre Wahl: ")
    
    new_value = input("Geben Sie den neuen Wert ein: ")
    
    if choice == '1': old_log['task'] = new_value
    elif choice == '2': 
        old_log['status'] = new_value
        if new_value.lower().strip() == 'scheduled' and 'due_date' not in old_log:
            due_date = get_due_date()
            if due_date: old_log['due_date'] = due_date
            
    elif choice == '3': old_log['responsible'] = new_value
    elif choice == '4':
        try:
            # Annahme: Eingabe ist YYYY-MM-DD HH:MM
            dt_obj = datetime.strptime(new_value, "%Y-%m-%d %H:%M") 
            old_log['due_date'] = dt_obj.strftime(DATE_TIME_FORMAT_API)
            print(f"✅ Neuer Termin '{old_log['due_date']}' gesetzt.")
        except ValueError:
            print("❌ Ungültiges Datumsformat. Änderung abgebrochen.")
            return data
            
    elif choice == '5': 
        if new_value: old_log['document_link'] = new_value
        else: old_log.pop('document_link', None)
    
    else:
        print("Ungültige Wahl. Keine Änderung vorgenommen.")
        return data

    data['maintenance_log'][log_index] = old_log
    print(f"✅ Wartungseintrag #{log_index} erfolgreich geändert.")
    return data

def delete_entry(data):
    """Löscht einen Eintrag (Komponente oder Wartungsprotokoll)."""
    print("\n--- Eintrag löschen ---")
    print("1: Komponente löschen (z.B. A102)")
    print("2: Wartungseintrag löschen")
    choice = input("Ihre Wahl: ")

    if choice == '1':
        comp_id = input("ID der zu löschenden Komponente: ")
        initial_count = len(data.get('components', []))
        data['components'] = [c for c in data.get('components', []) if c.get('id') != comp_id]
        if len(data['components']) < initial_count:
            print(f"✅ Komponente mit ID '{comp_id}' gelöscht.")
        else:
            print(f"⚠️ Komponente mit ID '{comp_id}' nicht gefunden.")

    elif choice == '2':
        log_index, _ = find_maintenance_entry(data)
        if log_index is not None:
            del data['maintenance_log'][log_index]
            print(f"✅ Wartungseintrag #{log_index} erfolgreich gelöscht.")

    else:
        print("Ungültige Wahl.")
        
    return data

def delete_component_by_index(data, index):
    """Löscht eine Komponente anhand ihres globalen Index."""
    component_id = data['components'][index]['id']
    del data['components'][index]
    print(f"✅ Komponente '{component_id}' wurde gelöscht.")
    return data


# ==============================
# V. Paging
# ==============================

def write_output_to_file(data_function, data, filename):
    """Schreibt die Ausgabe einer Lese-Funktion in eine temporäre Datei zur Paging-Vorbereitung."""
    temp_file = os.path.join(os.getcwd(), filename)
    
    import sys
    original_stdout = sys.stdout 
    
    try:
        with open(temp_file, 'w', encoding='utf-8') as f:
            sys.stdout = f 
            
            # Die Funktion display_scheduled_tasks muss im Paging-Modus das interaktive Menü unterdrücken
            if data_function == display_scheduled_tasks:
                data_function(data, show_interactive_menu=False)
            else:
                data_function(data, show_interactive_menu=False) 
                
        sys.stdout = original_stdout 
        
        print(f"\n✅ Ausgabe in '{temp_file}' gespeichert.")
        print("--------------------------------------------------")
        print("Zum seitenweisen Lesen im Terminal bitte ausführen:")
        print(f"less {temp_file}")
        print("--------------------------------------------------")
    except Exception as e:
        sys.stdout = original_stdout 
        print(f"❌ Fehler beim Schreiben der Datei: {e}")

def display_wrapper_full_data(data, show_interactive_menu=True):
    """Wrapper für die vollständige, rekursive Anzeige."""
    print("\n" + "="*50)
    print("  DIGITALER ZWILLING: VOLLSTÄNDIGE DATENSTRUKTUR")
    print("="*50)
    display_all_data_recursive(data)
    print("="*50)

# ==============================
# VI. MAIN: Hauptmenü
# ==============================

def main():
    """Hauptmenü und Programmlogik."""
    twin_data = load_data(FILE_NAME)
    
    if twin_data is None:
        return

    while True:
        print("\n" + "="*50)
        print("  DIGITAL TWIN MANAGEMENT (DTM) MENÜ")
        print("="*50)
        print("--- READ ---")
        print("1: Alle Daten hierarchisch auslesen")
        print("2: ALLE Schedules (Vergangenheit & Zukunft) anzeigen & Link öffnen")
        print("7: Komponenten nach GESCHOSS filtern & bearbeiten (inkl. Properties-Update)")
        print("11: ALLE DATEN seitenweise anzeigen (via less)")
        print("22: ALLE SCHEDULES seitenweise anzeigen (via less)")
        print("--- CREATE ---")
        print("3: Neue Komponente hinzufügen")
        print("4: Neuen Wartungseintrag hinzufügen")
        print("--- UPDATE & DELETE ---")
        print("5: Wartungseintrag Ändern")
        print("6: Eintrag Löschen (Komponente / Log)")
        print("0: Speichern & Beenden")
        print("="*50)
        choice = input("Ihre Wahl: ")

        if choice == '1':
            display_wrapper_full_data(twin_data)
        elif choice == '2':
            scheduled = display_scheduled_tasks(twin_data) 
            if scheduled:
                open_document_link(scheduled)
        elif choice == '7':
            # Die Komponente-Bearbeitung gibt die geänderten Daten zurück
            twin_data = display_components_by_level(twin_data) 
        elif choice == '11':
            write_output_to_file(display_wrapper_full_data, twin_data, "temp_dt_full.txt")
        elif choice == '22':
            write_output_to_file(display_scheduled_tasks, twin_data, "temp_dt_schedules.txt")
        elif choice == '3':
            twin_data = add_new_component(twin_data)
        elif choice == '4':
            twin_data = add_maintenance_log(twin_data)
        elif choice == '5':
            twin_data = modify_maintenance_log(twin_data)
        elif choice == '6':
            twin_data = delete_entry(twin_data)
        elif choice == '0':
            save_data(twin_data, FILE_NAME)
            print("Programm beendet.")
            break
        else:
            print("Ungültige Eingabe, bitte versuchen Sie es erneut.")


if __name__ == "__main__":
    main()