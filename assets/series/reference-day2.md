REFERENCE A (style: one concept, deep)

Linux Shell Scripting · Day 2/10

On a directory, the x bit has nothing to do with running anything.

It means "you may enter". That one detail explains a whole family of confusing errors.

Try it:
mkdir demo && touch demo/notes.txt
chmod 644 demo
ls demo → works, because r lets you list the names
cat demo/notes.txt → Permission denied

On a directory: r = read the list of names, w = create, delete or rename entries, x = go inside and reach anything you already know the name of.

So "Permission denied" on a file you can clearly see is usually not about the file. Check every directory on the path:
namei -l /var/www/app/config.yaml

It prints owner and mode for each step from / down. The broken link is almost always a parent directory missing x for your user.

It's also why chmod 777 seems to "fix" things: it hides which bit was missing. The real fix is usually one bit on one directory, plus chown so the service user owns its files.

Day 3: your first script, and why it won't run until you chmod +x it.

REFERENCE B (style: cheat sheet worth saving)

Linux Shell Scripting · Day 2/10
The navigation and permissions sheet worth keeping pinned.

Moving around
pwd → where am I
cd - → back to the previous directory
ls -lah → everything, human-readable sizes, hidden files
tree -L 2 → structure at a glance

Files
cp -a src/ dst/ → copy and keep owners, modes, timestamps
mv -n a b → rename, never overwrite
rm -i *.log → ask before each delete
find /var/log -name "*.gz" -mtime +30 → rotated logs older than 30 days

Permissions
-rw-r----- → owner read/write, group read, others nothing
chmod 640 file → the same thing in numbers (r=4, w=2, x=1)
chmod u+x deploy.sh → execute for the owner only
chown -R app:app /srv/app → hand a directory to the service user
stat file → exact mode, owner and last change time

Two defaults worth changing early: use cp -a when copying configs (plain cp drops ownership), and run find ... -print before find ... -delete. Same filter, you just read the list first.

Day 3: your first bash script.

REFERENCE C (style: misconceptions)

Linux Shell Scripting · Day 2/10

Three beliefs about Linux files that cost beginners hours.

1. "chmod 777 fixes permission problems."
It removes the error and the protection together. The usual cause is ownership: the files belong to root, the service runs as www-data.
sudo chown -R www-data:www-data /var/www/app fixes the cause instead.

2. "If I can see the file, I can read it."
ls needs read on the directory. cat needs read on the file and x on every directory above it. namei -l /path/to/file shows exactly where the chain breaks.

3. "rm sends it to the trash."
Servers have no trash. List the exact path with ls before any rm -rf, and with find, print first, read, then delete.

Reading ls -l in one line:
-rwxr-x--- → owner read/write/run, group read/run, others nothing → chmod 750

Day 3: your first bash script.
