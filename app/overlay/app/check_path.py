import sys
p=sys.argv[1] if len(sys.argv)>1 else ""
sys.exit(2 if "!" in p else 0)
