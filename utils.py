import random
from costs import check_hard_constraints, subjects_order_cost, empty_space_groups_cost, empty_space_teachers_cost, free_hour
from model import Class, Classroom, Data

# Define periods for 9:30 AM - 4:15 PM schedule
PERIODS = [
    "9:30-10:30", "10:30-11:30", "11:30-12:40", "12:40-1:40",  # P1-P4
    "1:40-2:15 (Lunch)", "2:15-3:15", "3:15-4:15"              # P5 (Lunch), P6-P7
]
DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT"]

def load_data(file_path, teachers_empty_space, groups_empty_space, subjects_order):
    data = Data(groups=set(), teachers={}, classes={}, classrooms={})
    current_section = None

    try:
        with open(file_path, 'r') as file:
            print(f"Reading file: {file_path}")
            for line in file:
                line = line.strip()
                print(f"Processing line: {line}")
                if not line:
                    continue  # Skip empty lines
                if line.startswith('#'):
                    # Only update section if it's a main section header
                    if line in ['# Teachers', '# Classrooms', '# Classes']:
                        current_section = line[1:].strip()
                        print(f"Set current_section to: {current_section}")
                    continue  # Skip other comments like # Monday, # Tuesday, etc.
                parts = [p.strip() for p in line.split(',')]
                if current_section == 'Teachers':
                    teacher_id, name = parts
                    data.teachers[teacher_id] = name
                    teachers_empty_space[name] = []
                    print(f"Added teacher: {teacher_id}, {name}")
                elif current_section == 'Classrooms':
                    room_id, name, capacity = parts
                    data.classrooms[room_id] = Classroom(name, capacity)
                    print(f"Added classroom: {room_id}, {name}")
                elif current_section == 'Classes':
                    if len(parts) != 6:
                        print(f"Skipping invalid class line: {line}")
                        continue
                    class_id, teacher_id, subject, class_type, duration, group_id = parts
                    data.classes[class_id] = Class([group_id], teacher_id, subject, class_type, duration, [0, 1])
                    data.groups.add(group_id)
                    groups_empty_space[group_id] = []
                    subjects_order[(subject, group_id)] = [-1, -1, -1]
                    print(f"Added class: {class_id}, {subject}")
    except FileNotFoundError:
        print(f"Error: File {file_path} not found!")
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")

    print(f"Loaded {len(data.classes)} classes")
    return data

def set_up(num_columns, num_rows=60):
    matrix = []
    free = []
    for i in range(num_rows):
        matrix.append([None] * num_columns)
        for j in range(num_columns):
            free.append((i, j))
    return matrix, free

def show_timetable(matrix, data):
    print(f"{'Day/Period':15}", end='')
    for period in PERIODS:
        print(f"{period:15}", end='')
    print()

    for day_idx in range(len(DAYS)):
        day = DAYS[day_idx]
        print(f"{day:15}", end='')
        for period_idx in range(len(PERIODS)):
            slot = day_idx * len(PERIODS) + period_idx
            if period_idx == 4:  # Lunch
                print(f"{'LUNCH':15}", end='')
            elif slot < len(matrix) and matrix[slot][0] is not None:
                class_id = matrix[slot][0]
                classs = data.classes[class_id]
                teacher_name = data.teachers[classs.teacher]
                teacher_abbr = {
                    "K. Padma": "KP",
                    "Dr. Abdul Azeem": "Dr.AA",
                    "T. Sujanavan": "TSA",
                    "B. Janaiah": "BJ",
                    "K. Murali Krishna": "KMK",
                    "T. Srikanth": "TSK",
                    "Dr. Namitha Parati": "Dr.NP",
                    "Phani Prasad": "PPP",
                    "T. Lakshmi": "TL",
                    "N. Sabitha": "NS",
                    "P. Ashwini": "PA",
                    "Dr. V. Sridhar": "Dr.VS",
                    "P. Neelakanta Rao": "PNR",
                    "External CRT Faculty": ""
                }.get(teacher_name, "")
                text = f"{classs.subject}"
                if teacher_abbr:
                    text += f" ({teacher_abbr})"
                print(f"{text:15}", end='')
            else:
                print(f"{'':15}", end='')
        print()

def write_solution_to_file(matrix, data, filled, filepath, groups_empty_space, teachers_empty_space, subjects_order):
    f = open('solution_files/sol_' + filepath, 'w')

    f.write('-------------------------- STATISTICS --------------------------\n')
    cost_hard = check_hard_constraints(matrix, data)
    if cost_hard == 0:
        f.write('\nHard constraints satisfied: 100.00 %\n')
    else:
        f.write('Hard constraints NOT satisfied, cost: {}\n'.format(cost_hard))
    f.write('Soft constraints satisfied: {:.02f} %\n\n'.format(subjects_order_cost(subjects_order)))

    empty_groups, max_empty_group, average_empty_groups = empty_space_groups_cost(groups_empty_space)
    f.write('TOTAL empty space for all GROUPS and all days: {}\n'.format(empty_groups))
    f.write('MAX empty space for GROUP in day: {}\n'.format(max_empty_group))
    f.write('AVERAGE empty space for GROUPS per week: {:.02f}\n\n'.format(average_empty_groups))

    empty_teachers, max_empty_teacher, average_empty_teachers = empty_space_teachers_cost(teachers_empty_space)
    f.write('TOTAL empty space for all TEACHERS and all days: {}\n'.format(empty_teachers))
    f.write('MAX empty space for TEACHER in day: {}\n'.format(max_empty_teacher))
    f.write('AVERAGE empty space for TEACHERS per week: {:.02f}\n\n'.format(average_empty_teachers))

    f_hour = free_hour(matrix)
    if f_hour != -1:
        f.write('Free term -> {}\n'.format(f_hour))
    else:
        f.write('NO hours without classes.\n')

    groups_dict = {idx: name for name, idx in enumerate(data.groups)}
    f.write('\n--------------------------- SCHEDULE ---------------------------')
    for class_index, times in filled.items():
        c = data.classes[class_index]
        groups = ' '.join(str(g) for g in c.groups)
        f.write(f'\n\nClass {class_index}\n')
        f.write(f'Teacher: {data.teachers[c.teacher]} \nSubject: {c.subject} \nGroups: {groups} \nType: {c.type} \nDuration: {c.duration} hour(s)')
        room = list(data.classrooms.values())[times[0][1]]
        day_idx = times[0][0] // len(PERIODS)
        period_idx = times[0][0] % len(PERIODS)
        f.write(f'\nClassroom: {room.name}\nTime: {DAYS[day_idx]} {PERIODS[period_idx]}')
    f.close()

def show_statistics(matrix, data, subjects_order, groups_empty_space, teachers_empty_space):
    cost_hard = check_hard_constraints(matrix, data)
    if cost_hard == 0:
        print('Hard constraints satisfied: 100.00 %')
    else:
        print('Hard constraints NOT satisfied, cost: {}'.format(cost_hard))
    print('Soft constraints satisfied: {:.02f} %\n'.format(subjects_order_cost(subjects_order)))

    empty_groups, max_empty_group, average_empty_groups = empty_space_groups_cost(groups_empty_space)
    print('TOTAL empty space for all GROUPS and all days: ', empty_groups)
    print('MAX empty space for GROUP in day: ', max_empty_group)
    print('AVERAGE empty space for GROUPS per week: {:.02f}\n'.format(average_empty_groups))

    empty_teachers, max_empty_teacher, average_empty_teachers = empty_space_teachers_cost(teachers_empty_space)
    print('TOTAL empty space for all TEACHERS and all days: ', empty_teachers)
    print('MAX empty space for TEACHER in day: ', max_empty_teacher)
    print('AVERAGE empty space for TEACHERS per week: {:.02f}\n'.format(average_empty_teachers))

    f_hour = free_hour(matrix)
    if f_hour != -1:
        print('Free term ->', f_hour)
    else:
        print('NO hours without classes.')