try:
    import trl
    print(f"TRL version: {trl.__version__}")
except:
    print("TRL not found")

try:
    from trl import SFTConfig
    print("SFTConfig available")
except ImportError:
    print("SFTConfig NOT available")
