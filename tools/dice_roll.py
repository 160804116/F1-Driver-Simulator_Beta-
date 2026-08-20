import random
import sys

def dice_roll(sides=100):
    """通用掷骰函数"""
    return random.randint(1, sides)

def main():
    # 获取命令行参数，如果没有则使用默认值
    if len(sys.argv) > 1:
        try:
            sides = int(sys.argv[1])
        except:
            sides = 100
    else:
        sides = 100

    result = dice_roll(sides)
    print(f"骰子点数 (1-{sides}): {result}")

if __name__ == "__main__":
    main()