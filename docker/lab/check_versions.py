from packaging.version import Version
a, b = Version("1.10.0"), Version("1.9.2")
print("packaging in lab derivative; 1.10.0 > 1.9.2:", a > b)
