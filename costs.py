def subjects_order_cost(subjects_order):
    """
    Calculates percentage of soft constraints - order of subjects (P, V, L).
    :param subjects_order: dictionary where key = (name of the subject, index of the group), value = [int, int, int]
    where ints represent start times (row in matrix) for types of classes P, V and L respectively. If start time is -1
    it means that that subject does not have that type of class.
    :return: percentage of satisfied constraints
    """
    cost = 0
    total = 0

    for (subject, group_index), times in subjects_order.items():
        if times[0] != -1 and times[1] != -1:
            total += 1
            if times[0] > times[1]:
                cost += 1
        if times[0] != -1 and times[2] != -1:
            total += 1
            if times[0] > times[2]:
                cost += 1
        if times[1] != -1 and times[2] != -1:
            total += 1
            if times[1] > times[2]:
                cost += 1

    if total == 0:
        return 100.0  # No order constraints to violate
    return 100 * (total - cost) / total

def empty_space_groups_cost(groups_empty_space):
    cost = 0
    max_empty = 0
    for group_index, times in groups_empty_space.items():
        times.sort()
        empty_per_day = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}  # 6 days
        for i in range(1, len(times)):
            a = times[i-1]
            b = times[i]
            diff = b - a
            if a // 7 == b // 7 and diff > 1:
                empty_per_day[a // 7] += diff - 1
                cost += diff - 1
        for key, value in empty_per_day.items():
            if max_empty < value:
                max_empty = value
    return cost, max_empty, cost / len(groups_empty_space) if groups_empty_space else 0

def empty_space_teachers_cost(teachers_empty_space):
    cost = 0
    max_empty = 0
    for teacher_name, times in teachers_empty_space.items():
        times.sort()
        empty_per_day = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}  # 6 days
        for i in range(1, len(times)):
            a = times[i - 1]
            b = times[i]
            diff = b - a
            if a // 7 == b // 7 and diff > 1:
                empty_per_day[a // 7] += diff - 1
                cost += diff - 1
        for key, value in empty_per_day.items():
            if max_empty < value:
                max_empty = value
    return cost, max_empty, cost / len(teachers_empty_space) if teachers_empty_space else 0

def free_hour(matrix):
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    hours = ["9:30", "10:30", "11:30", "12:40", "1:40 (Lunch)", "2:15", "3:15"]
    for i in range(len(matrix)):
        exists = True
        for j in range(len(matrix[i])):
            if matrix[i][j] is not None:
                exists = False
                break
        if exists and i % 7 != 4:  # Exclude lunch
            return f'{days[i // 7]}: {hours[i % 7]}'
    return -1

def hard_constraints_cost(matrix, data):
    cost_class = {c: 0 for c in data.classes}
    cost_classrooms = 0
    cost_teacher = 0
    cost_group = 0
    for i in range(len(matrix)):
        for j in range(len(matrix[i])):
            field = matrix[i][j]
            if field is not None:
                c1 = data.classes[field]
                if j not in c1.classrooms:
                    cost_classrooms += 1
                    cost_class[field] += 1
                for k in range(j + 1, len(matrix[i])):
                    next_field = matrix[i][k]
                    if next_field is not None:
                        c2 = data.classes[next_field]
                        if c1.teacher == c2.teacher:
                            cost_teacher += 1
                            cost_class[field] += 1
                        g1 = c1.groups
                        g2 = c2.groups
                        for g in g1:
                            if g in g2:
                                cost_group += 1
                                cost_class[field] += 1
    total_cost = cost_teacher + cost_classrooms + cost_group
    return total_cost, cost_class, cost_teacher, cost_classrooms, cost_group

def check_hard_constraints(matrix, data):
    overlaps = 0
    for i in range(len(matrix)):
        for j in range(len(matrix[i])):
            field = matrix[i][j]
            if field is not None:
                c1 = data.classes[field]
                if j not in c1.classrooms:
                    overlaps += 1
                for k in range(len(matrix[i])):
                    if k != j:
                        next_field = matrix[i][k]
                        if next_field is not None:
                            c2 = data.classes[next_field]
                            if c1.teacher == c2.teacher:
                                overlaps += 1
                            g1 = c1.groups
                            g2 = c2.groups
                            for g in g1:
                                if g in g2:
                                    overlaps += 1
    return overlaps