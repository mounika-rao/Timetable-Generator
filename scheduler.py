import random
import time  # For seeding randomness
from utils import load_data, show_timetable, set_up, show_statistics, write_solution_to_file
from costs import check_hard_constraints, hard_constraints_cost, empty_space_groups_cost, empty_space_teachers_cost, free_hour
import copy
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

# Define periods (9:30 AM - 4:15 PM, 7 periods, 5th is lunch)
PERIODS = [
    "9:30-10:30", "10:30-11:30", "11:30-12:40", "12:40-1:40",  # P1-P4
    "1:40-2:15 (Lunch)", "2:15-3:15", "3:15-4:15"              # P5 (Lunch), P6-P7
]
DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT"]

def initial_population(data, matrix, free, filled, groups_empty_space, teachers_empty_space, subjects_order):
    classes = data.classes
    if not classes:
        print("No classes to schedule!")
        return
    
    # Seed randomness with current time to ensure different runs
    random.seed(time.time())
    
    class_list = list(classes.items())
    random.shuffle(class_list)
    
    # Exclude Saturday slots (day_idx 5) and specific slots from initial random placement
    reserved_slots = set()
    for slot in [35, 36, 37, 38, 40, 41]:  # Saturday 9:30-11:30 (JAVA LAB-VI), 11:30-12:40 (INDUSTRY TRAINING), 12:40-1:40 (DAA), 2:15-3:15 (IOTA), 3:15-4:15 (DM)
        for i in range(2):  # Account for duration up to 2 slots
            if slot - i >= 35:  # Ensure we don't go before Saturday
                reserved_slots.add(slot - i)
            if slot + i <= 41:  # Ensure we don't go after Saturday
                reserved_slots.add(slot + i)
    free_slots = [slot for slot in free if slot[0] not in reserved_slots]
    random.shuffle(free_slots)
    
    # Place classes in random slots (excluding reserved slots)
    for index, classs in class_list:
        # Skip classes that are meant for Saturday
        if index in ['26', '27', '3', '6', '16']:  # JAVA LAB-VI, INDUSTRY TRAINING, DAA, IOTA, DM
            continue
        placed = False
        for start_field in free_slots:
            start_time = start_field[0]
            if start_time % 7 == 4:  # Skip lunch
                continue
            end_time = start_time + int(classs.duration) - 1
            if end_time >= 42:  # Beyond Saturday 4:15 (6 days * 7 periods)
                continue
            classroom_index = classs.classrooms[0]  # Use first available classroom (0 or 1)
            if start_field[1] != classroom_index:
                continue
            found = True
            for i in range(int(classs.duration)):
                field = (start_time + i, start_field[1])
                if field not in free:
                    found = False
                    break
            if found and valid_teacher_group_row(matrix, data, index, start_time):
                for group_index in classs.groups:
                    insert_order(subjects_order, classs.subject, group_index, classs.type, start_time)
                    for i in range(int(classs.duration)):
                        groups_empty_space[group_index].append(start_time + i)
                for i in range(int(classs.duration)):
                    teacher_name = data.teachers[classs.teacher]
                    filled.setdefault(index, []).append((start_time + i, start_field[1]))
                    free.remove((start_time + i, start_field[1]))
                    teachers_empty_space[teacher_name].append(start_time + i)
                for i in range(int(classs.duration)):
                    matrix[start_time + i][start_field[1]] = index
                placed = True
                break
        if not placed:
            print(f"Warning: Could not place class {index} - no valid slot found")

    # Fill Saturday slots with specific classes
    saturday_slots = [
        (5, 0),  # 9:30-10:30: JAVA LAB-VI (duration 2)
        (5, 2),  # 11:30-12:40: INDUSTRY TRAINING
        (5, 3),  # 12:40-1:40: DAA
        (5, 5),  # 2:15-3:15: IOTA
        (5, 6)   # 3:15-4:15: DM
    ]
    saturday_classes = [
        (26, "JAVA LAB-VI", "1", 2),  # JAVA LAB-VI (KP), duration 2
        (27, "INDUSTRY TRAINING", "12", 1),  # INDUSTRY TRAINING (Dr.VS), duration 1
        (3, "DAA", "4", 1),  # DAA (BJ), duration 1
        (6, "IOTA", "3", 1),  # IOTA (TSA), duration 1
        (16, "DM", "6", 1)    # DM (TSK), duration 1
    ]

    for (day_idx, period_idx), (class_id, subject, teacher_id, duration) in zip(saturday_slots, saturday_classes):
        start_time = day_idx * len(PERIODS) + period_idx
        classroom_index = 0  # Use IT-117
        found = True
        for i in range(duration):
            field = (start_time + i, classroom_index)
            if field not in free:
                found = False
                break
        if found:
            classs = data.classes[str(class_id)]
            for group_index in classs.groups:
                insert_order(subjects_order, classs.subject, group_index, classs.type, start_time)
                for i in range(duration):
                    groups_empty_space[group_index].append(start_time + i)
            for i in range(duration):
                teacher_name = data.teachers[teacher_id]
                filled.setdefault(str(class_id), []).append((start_time + i, classroom_index))
                free.remove((start_time + i, classroom_index))
                teachers_empty_space[teacher_name].append(start_time + i)
                matrix[start_time + i][classroom_index] = str(class_id)
        else:
            print(f"Could not place class {class_id} on Saturday at slot {start_time} - slot not free!")

def insert_order(subjects_order, subject, group, type, start_time):
    times = subjects_order[(subject, group)]
    if type == 'P':
        times[0] = start_time
    elif type == 'V':
        times[1] = start_time
    else:
        times[2] = start_time
    subjects_order[(subject, group)] = times

def valid_teacher_group_row(matrix, data, index_class, row, allow_same_class=False):
    c1 = data.classes[index_class]
    day_idx = row // len(PERIODS)
    period_idx = row % len(PERIODS)

    # Check for group and teacher conflicts in the same row
    for j in range(len(matrix[row])):
        if matrix[row][j] is not None:
            c2 = data.classes[matrix[row][j]]
            if c1.teacher == c2.teacher or any(g in c1.groups for g in c2.groups):
                return False

    # Check if the same class (subject) is already scheduled on the same day
    if not allow_same_class:
        day_start = day_idx * len(PERIODS)
        day_end = day_start + len(PERIODS) - 1
        for slot in range(day_start, day_end + 1):
            if slot == row or slot % len(PERIODS) == 4:  # Skip the current slot and lunch
                continue
            for room in range(len(matrix[slot])):
                if matrix[slot][room] is not None:
                    c2 = data.classes[matrix[slot][room]]
                    # Allow labs to span 2 periods as a single session
                    if c1.subject == c2.subject:
                        # Check if c2 is a lab (duration 2) and if the current slot is part of the same lab session
                        if c2.duration == 2:
                            start_slot = slot
                            if slot > day_start and matrix[slot-1][room] == matrix[slot][room]:
                                start_slot = slot - 1
                            if row in [start_slot, start_slot + 1]:
                                continue  # Part of the same lab session, allow it
                        return False

    # Check if the teacher has a class in the previous or next slot on the same day
    if period_idx > 0 and period_idx != 5:  # Not the first slot after lunch
        prev_slot = row - 1
        if prev_slot % len(PERIODS) != 4:  # Not lunch
            for room in range(len(matrix[prev_slot])):
                if matrix[prev_slot][room] is not None:
                    c2 = data.classes[matrix[prev_slot][room]]
                    if c1.teacher == c2.teacher:
                        # Allow if c2 is a lab and prev_slot is part of the lab session
                        if c2.duration == 2 and prev_slot + 1 == row and matrix[prev_slot][room] == matrix[row][room]:
                            continue
                        return False
    if period_idx < len(PERIODS) - 1 and period_idx != 3:  # Not the last slot before lunch
        next_slot = row + 1
        if next_slot % len(PERIODS) != 4:  # Not lunch
            for room in range(len(matrix[next_slot])):
                if matrix[next_slot][room] is not None:
                    c2 = data.classes[matrix[next_slot][room]]
                    if c1.teacher == c2.teacher:
                        # Allow if c1 is a lab and next_slot is part of the lab session
                        if c1.duration == 2 and row + 1 == next_slot and matrix[row][room] == matrix[next_slot][room]:
                            continue
                        return False

    # Check if the teacher already has 3 classes on the same day
    teacher_count = 0
    day_start = day_idx * len(PERIODS)
    day_end = day_start + len(PERIODS) - 1
    scheduled_subjects = set()
    for slot in range(day_start, day_end + 1):
        if slot % len(PERIODS) == 4:  # Skip lunch
            continue
        for room in range(len(matrix[slot])):
            if matrix[slot][room] is not None:
                c2 = data.classes[matrix[slot][room]]
                if c1.teacher == c2.teacher:
                    # Count each subject appearance as one class, even if it's a lab
                    if c2.subject not in scheduled_subjects:
                        teacher_count += 1
                        scheduled_subjects.add(c2.subject)
    if teacher_count >= 3:
        return False

    return True

def schedule_classes(data, matrix, free, filled, groups_empty_space, teachers_empty_space, subjects_order):
    # Seed randomness with current time to ensure different runs
    random.seed(time.time())
    
    # Step 1: Place all 29 classes while respecting constraints as much as possible
    class_list = list(data.classes.items())
    random.shuffle(class_list)
    free_slots = free.copy()
    random.shuffle(free_slots)
    
    for index, classs in class_list:
        placed = False
        for start_field in free_slots:
            start_time = start_field[0]
            if start_time % 7 == 4:  # Skip lunch
                continue
            end_time = start_time + int(classs.duration) - 1
            if end_time >= 42:  # Beyond Saturday 4:15 (6 days * 7 periods)
                continue
            classroom_index = classs.classrooms[0]  # Use first available classroom (0 or 1)
            if start_field[1] != classroom_index:
                continue
            found = True
            for i in range(int(classs.duration)):
                field = (start_time + i, start_field[1])
                if field not in free:
                    found = False
                    break
            if found and valid_teacher_group_row(matrix, data, index, start_time):
                for group_index in classs.groups:
                    insert_order(subjects_order, classs.subject, group_index, classs.type, start_time)
                    for i in range(int(classs.duration)):
                        groups_empty_space[group_index].append(start_time + i)
                for i in range(int(classs.duration)):
                    teacher_name = data.teachers[classs.teacher]
                    filled.setdefault(index, []).append((start_time + i, start_field[1]))
                    free.remove((start_time + i, start_field[1]))
                    teachers_empty_space[teacher_name].append(start_time + i)
                for i in range(int(classs.duration)):
                    matrix[start_time + i][start_field[1]] = index
                placed = True
                break
        if not placed:
            print(f"Warning: Could not place class {index} - no valid slot found")

    # Step 2: Fill remaining slots by duplicating classes
    free_slots = [(slot, room) for slot in range(42) for room in range(len(data.classrooms)) if slot % 7 != 4 and matrix[slot][room] is None]
    random.shuffle(free_slots)
    duplicate_counter = 0
    # Prefer non-lab classes for duplication to avoid consecutive class issues
    non_lab_classes = [(index, classs) for index, classs in class_list if classs.duration == 1]
    random.shuffle(non_lab_classes)
    
    for start_field in free_slots:
        start_time = start_field[0]
        classroom_index = start_field[1]
        for index, classs in non_lab_classes:
            end_time = start_time + int(classs.duration) - 1
            if start_time % 7 > end_time % 7 or end_time >= 42:
                continue
            if classroom_index not in classs.classrooms:
                continue
            found = True
            for i in range(int(classs.duration)):
                field = (start_time + i, classroom_index)
                if matrix[start_time + i][classroom_index] is not None or (start_time + i) % 7 == 4:
                    found = False
                    break
                # Allow same class on the same day to fill gaps, but still respect consecutive classes and max 3 classes per day
                if not valid_teacher_group_row(matrix, data, index, start_time + i, allow_same_class=True):
                    found = False
                    break
            if found:
                duplicate_counter += 1
                new_index = f"{index}_dup_{duplicate_counter}"
                data.classes[new_index] = copy.deepcopy(classs)  # Create a duplicate class
                for group_index in classs.groups:
                    insert_order(subjects_order, classs.subject, group_index, classs.type, start_time)
                    for i in range(int(classs.duration)):
                        groups_empty_space[group_index].append(start_time + i)
                for i in range(int(classs.duration)):
                    teacher_name = data.teachers[classs.teacher]
                    filled.setdefault(new_index, []).append((start_time + i, classroom_index))
                    free.remove((start_time + i, start_field[1]))
                    teachers_empty_space[teacher_name].append(start_time + i)
                    matrix[start_time + i][classroom_index] = new_index
                break

def main():
    filled = {}
    subjects_order = {}
    groups_empty_space = {}
    teachers_empty_space = {}
    file = 'my_schedule.txt'
    data = load_data('test_files/' + file, teachers_empty_space, groups_empty_space, subjects_order)
    matrix, free = set_up(len(data.classrooms), num_rows=42)  # 6 days * 7 periods
    initial_population(data, matrix, free, filled, groups_empty_space, teachers_empty_space, subjects_order)
    total, _, _, _, _ = hard_constraints_cost(matrix, data)
    print(f'Initial cost of hard constraints: {total}')
    schedule_classes(data, matrix, free, filled, groups_empty_space, teachers_empty_space, subjects_order)
    print('STATISTICS')
    show_statistics(matrix, data, subjects_order, groups_empty_space, teachers_empty_space)
    print('TIMETABLE AFTER SCHEDULING')
    show_timetable(matrix, data)
    write_solution_to_file(matrix, data, filled, file, groups_empty_space, teachers_empty_space, subjects_order)
    generate_timetable_image(matrix, data, "timetable_output.png")

def resource_utilization_cost(matrix, data):
    peak_slots = [0, 1, 2, 7, 8, 9, 14, 15, 16, 21, 22, 23, 28, 29, 30, 35, 36, 37]  # 9:30-12:40 daily
    cost = 0
    num_classrooms = len(data.classrooms)
    for slot in peak_slots:
        used = False
        for room in range(num_classrooms):
            if matrix[slot][room] is not None:
                used = True
                break
        if not used:
            cost += 5
    return cost

def generate_timetable_image(matrix, data, output_file):
    cell_width, cell_height = 180, 70  # Increase cell size for better readability
    width = cell_width * (len(DAYS) + 1)  # +1 for time column
    height = cell_height * (len(PERIODS) + 6)  # +6 for header rows and legend
    img = Image.new('RGB', (width, height), (240, 240, 240))  # Light gray background
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 18)  # Larger font for better readability
        header_font = ImageFont.truetype("arialbd.ttf", 20)  # Bold font for headers
        legend_font = ImageFont.truetype("arial.ttf", 14)  # Smaller font for legend
    except:
        font = ImageFont.load_default()
        header_font = ImageFont.load_default()
        legend_font = ImageFont.load_default()

    # Draw gradient header background
    for i in range(100):  # Gradient height
        color = (int(50 + (i / 100) * (200 - 50)), int(150 + (i / 100) * (255 - 150)), 255)  # Blue gradient
        draw.line([(0, i), (width, i)], fill=color)

    # Header
    draw.text((20, 20), "B.E. CSE-IOT-CS-BCT: Room No. IT-117 (CSE Block First Floor)", font=header_font, fill='white')
    draw.text((20, 50), "Class Advisor: T. Lakshmi, Asst. Professor", font=header_font, fill='white')

    # Draw timetable grid with shadow effect
    grid_start_y = 110
    grid_width = cell_width * (len(DAYS) + 1)
    grid_height = cell_height * (len(PERIODS) + 1)
    # Shadow
    draw.rectangle([(15, grid_start_y + 5), (15 + grid_width + 5, grid_start_y + grid_height + 5)], fill=(200, 200, 200))
    # Main grid background
    draw.rectangle([(10, grid_start_y), (10 + grid_width, grid_start_y + grid_height)], fill='white', outline='black', width=2)

    # Column headers (Days)
    for i, day in enumerate(["Day/Period"] + DAYS):
        x = 10 + i * cell_width
        y = grid_start_y
        draw.rectangle([(x, y), (x + cell_width, y + cell_height)], fill=(100, 150, 255), outline='black')
        bbox = draw.textbbox((0, 0), day, font=header_font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        text_x = x + (cell_width - text_width) // 2
        text_y = y + (cell_height - text_height) // 2
        draw.text((text_x, text_y), day, font=header_font, fill='white')

    # Row headers (Periods) and timetable content
    subject_colors = {
        "CO & ALP": (255, 182, 193),  # Light pink
        "CN": (144, 238, 144),        # Light green
        "DAA": (173, 216, 230),       # Light blue
        "CO & IOT LAB": (255, 255, 224),  # Light yellow
        "CRT": (224, 255, 255),       # Light cyan
        "IOTA": (255, 218, 185),      # Peach
        "JAVA": (221, 160, 221),      # Plum
        "DM": (135, 206, 250),        # Sky blue
        "CRT LAB-IV": (255, 192, 203),  # Pink
        "JAVA LAB-VI": (152, 251, 152),  # Pale green
        "CN LAB-VI": (255, 228, 181),  # Moccasin
        "INDUSTRY TRAINING": (144, 238, 144),  # Light green
        "TUTORIAL": (255, 182, 193),  # Light pink
        "COUNSELLING": (173, 216, 230)  # Light blue
    }

    for period_idx, period in enumerate(PERIODS):
        y = grid_start_y + (period_idx + 1) * cell_height
        # Alternating row colors
        row_color = (245, 245, 245) if period_idx % 2 == 0 else (255, 255, 255)
        for day_idx in range(len(DAYS) + 1):
            x = 10 + day_idx * cell_width
            draw.rectangle([(x, y), (x + cell_width, y + cell_height)], fill=row_color, outline='black')

        # Row header
        bbox = draw.textbbox((0, 0), period, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        text_x = 10 + (cell_width - text_width) // 2
        text_y = y + (cell_height - text_height) // 2
        draw.text((text_x, text_y), period, font=font, fill='black')

        # Timetable content
        for day_idx in range(len(DAYS)):
            x = 10 + (day_idx + 1) * cell_width
            slot = day_idx * len(PERIODS) + period_idx
            if period_idx == 4:  # Lunch
                draw.rectangle([(x, y), (x + cell_width, y + cell_height)], fill=(255, 99, 71), outline='black')  # Tomato color for lunch
                bbox = draw.textbbox((0, 0), "LUNCH", font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                text_x = x + (cell_width - text_width) // 2
                text_y = y + (cell_height - text_height) // 2
                draw.text((text_x, text_y), "LUNCH", font=font, fill='white')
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
                # Fill cell with subject-specific color
                draw.rectangle([(x, y), (x + cell_width, y + cell_height)], fill=subject_colors.get(classs.subject, (255, 255, 255)), outline='black')
                # Center-align text
                bbox = draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                text_x = x + (cell_width - text_width) // 2
                text_y = y + (cell_height - text_height) // 2
                draw.text((text_x, text_y), text, font=font, fill='black')

    # Draw legend
    legend_y = grid_start_y + grid_height + 20
    draw.text((20, legend_y), "Legend:", font=header_font, fill='black')
    legend_y += 30
    legend_x = 20
    for subject, color in subject_colors.items():
        draw.rectangle([(legend_x, legend_y), (legend_x + 20, legend_y + 20)], fill=color, outline='black')
        draw.text((legend_x + 30, legend_y), subject, font=legend_font, fill='black')
        legend_x += 150
        if legend_x > width - 150:
            legend_x = 20
            legend_y += 30

    # Enhance image quality
    enhancer = ImageEnhance.Sharpness(img)
    img = enhancer.enhance(2.0)  # Increase sharpness
    img.save(output_file, quality=95)  # High quality
    print(f"Timetable image saved as {output_file}")

if __name__ == "__main__":
    main()