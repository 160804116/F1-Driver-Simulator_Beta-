import random

def roll(dice_str):
    """掷骰函数"""
    if 'd' not in dice_str:
        return int(dice_str)
    parts = dice_str.lower().split('d')
    num_dice = int(parts[0]) if parts[0] else 1
    max_val = int(parts[1])
    results = [random.randint(1, max_val) for _ in range(num_dice)]
    if num_dice == 1:
        return results[0]
    return results

# 测试
print("1d100:", roll('1d100'))
print("1d10:", roll('1d10'))