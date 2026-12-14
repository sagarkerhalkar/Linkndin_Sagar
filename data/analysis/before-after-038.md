# #38 before / after

## Before

Linux Shell Scripting from Zero | Day 2

One wrong rm command can delete a production folder in a second. There is no recycle bin in Linux.

That is why this day matters. Yesterday we opened the terminal (Day 1). Today we learn to move around safely.

Think of Linux as a building. Folders are rooms, files are things inside, and permissions are the door locks.

The commands I use daily:

pwd  (where am I?)
ls -la  (show everything, with owners and permissions)
cd /var/log  (go there)
cp app.conf app.conf.bak  (copy)
mv old.txt new.txt  (move or rename)
find . -name "*.log"  (search)
chmod 640 secrets.txt  (owner reads/writes, group reads, others nothing)

Permissions are three digits: owner, group, others. Read = 4, write = 2, execute = 1. So 640 means 6 (4+2), 4, 0. chown user:group file changes who owns it.

Mistakes I have seen on real servers:

1. Running rm -rf with a variable or wildcard you have not echoed first. Run ls on the same path before you delete.
2. Fixing a permission error with chmod 777. It works, and it quietly opens the file to everyone.
3. Editing a config without cp file file.bak first. A 5-second backup saves hours.

Try this today: make a folder called practice, create three .log files inside with touch, find them with find, then set one to 640 and check it with ls -l.

Follow the series and comment "done" when you finish.

Next up, Day 3: your first bash script, with shebang, variables, echo, read and chmod +x.

#Linux #DevOps #LearnDevOps #ShellScripting #Bash #CloudComputing #TechCareers #SoftwareEngineering #SysAdmin #100DaysOfCode

## After

Linux Shell Scripting from Zero | Day 2

A mistyped rm command can wipe a production folder in under a second, and Linux has no recycle bin to pull it back from.

So today is about moving around safely. Day 1 got the terminal open, and Day 2 covers navigation, files and permissions. A building is a decent mental model here: folders are rooms, files are the things in them, and permissions are the locks on the doors.

These are the commands I use daily:

pwd  (where am I?)
ls -la  (show everything, with owners and permissions)
cd /var/log  (go there)
cp app.conf app.conf.bak  (copy)
mv old.txt new.txt  (move or rename)
find . -name "*.log"  (search)
chmod 640 secrets.txt  (owner reads/writes, group reads, others nothing)

Permissions are three digits covering owner, group and others, where read = 4, write = 2 and execute = 1. That makes 640 a 6 (4+2) for the owner, a 4 for the group and a 0 for everyone else. To change who owns a file, use chown user:group file.

Mistakes I've seen on real servers:

1. Running rm -rf on a variable or wildcard you haven't echoed first. Run ls against the same path before you delete anything.
2. "Fixing" a permission error with chmod 777. It works, and it also quietly opens the file to everyone.
3. Editing a config without running cp file file.bak first. The backup takes 5 seconds and can save you hours.

Your exercise for today: make a folder called practice, use touch to create three .log files inside it, locate them with find, then set one to 640 and confirm it with ls -l.

Follow the series and comment "done" when you finish. Day 3 is your first bash script, covering the shebang, variables, echo, read and chmod +x.

#Linux #DevOps #LearnDevOps #ShellScripting #Bash #CloudComputing #TechCareers #SoftwareEngineering #SysAdmin #100DaysOfCode
