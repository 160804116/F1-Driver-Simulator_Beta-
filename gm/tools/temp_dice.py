import random

def roll(dice_str, bonus=0, penalty=0):
    """
    掷骰函数。只负责掷骰与点数合成，不进行成功等级判定。
    
    - 普通掷骰（如 1d100, 5d10）：返回整数（单骰）或列表（多骰）。
    - 带奖励/惩罚的 1d100：返回最终合成的百分骰数值（1-100 整数）。
    """
    if 'd' not in dice_str:
        return int(dice_str)

    parts = dice_str.lower().split('d')
    num_dice = int(parts[0]) if parts[0] else 1
    max_val = int(parts[1])

    # 只有当骰型为 1d100 且传入了奖励/惩罚时才处理合成逻辑
    if max_val == 100 and num_dice == 1 and (bonus or penalty):
        
        # 1. 奖励与惩罚互斥抵消（限制在 0-2 之间）
        bonus = max(0, min(2, int(bonus)))
        penalty = max(0, min(2, int(penalty)))
        net = bonus - penalty
        if net > 0:
            bonus, penalty = net, 0
        elif net < 0:
            bonus, penalty = 0, -net
        else:
            bonus = penalty = 0

        # 2. 掷骰：固定 1 颗个位骰，根据奖励/惩罚数掷多颗十位骰
        units = random.randint(0, 9)
        extra = bonus + penalty
        tens_dice = [random.randint(0, 9) for _ in range(extra + 1)]
        
        # 3. 取十位：奖励取最小值，惩罚取最大值
        tens = min(tens_dice) if bonus else max(tens_dice)
        
        # 4. 合成最终结果（00 视为 100）
        total = tens * 10 + units
        if total == 0:
            total = 100
            
        return total

    # 普通掷骰逻辑（不支持奖励/惩罚）
    results = [random.randint(1, max_val) for _ in range(num_dice)]
    if num_dice == 1:
        return results[0]
    return results


if __name__ == "__main__":
    # 测试：普通 1d100
    print("普通 1d100:", roll('1d100'))
    
    # 测试：模拟你图片中的场景（比如一个带惩罚骰的干地驾驶判定）
    result = roll('1d100', penalty=1)
    print(f"惩罚骰 1d100 结果: {result}") 
    # AI 拿到这个数字后，根据 SV=79 自行查表：若结果>79则失败，若>=99则大失败。
    
    # 测试：奖励骰
    print("奖励骰 1d100 结果:", roll('1d100', bonus=2))