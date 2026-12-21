import shutil,subprocess,os
muts=[("backoff","factor ** (attempt - 1)","factor ** attempt"),("limiter","self.last = max(self.last, now)","self.last = now"),
("limiter","        if n > self.burst:\n            return None\n",""),("limiter","        tokens = min(self.burst","        self._refill(now)\n        tokens = min(self.burst"),
("heap","return len(self._entries)","return len(self._heap)"),("heap","entry = [-priority, old[1], id, True]","entry = [-priority, self._seq, id, True]; self._seq += 1"),
("graph","            out.append(batch[0])\n            done.add(batch[0])","            out.extend(batch)\n            done.update(batch)"),
("graph","path[path.index(cur):]","path"),("graph","            grew = bool(new)","            grew = False"),
("journal","{zlib.crc32(payload):08x} ","{zlib.crc32(payload):x} "),("journal",'data.split(b"\\n")[:-1]','data.split(b"\\n")'),
("runner","min(not_before[t.id] for t in open_)","not_before[open_[0].id]"),("runner",">= task.max_attempts","> task.max_attempts")]
for k,(m,a,b) in enumerate(muts):
    d=f"/tmp/claude-501/mut{k}"; shutil.rmtree(d,ignore_errors=True); shutil.copytree("ref/t4",d)
    p=f"{d}/taskq/{m}.py"; s=open(p).read(); assert s.count(a)==1,(m,a); open(p,"w").write(s.replace(a,b))
    r=subprocess.run([os.path.abspath("venv/bin/python"),"-m","pytest","-q","-p","no:cacheprovider","--rootdir=.",os.path.abspath("hidden/test_hidden_t4.py")],cwd=d,capture_output=True,text=True)
    v=subprocess.run([os.path.abspath("venv/bin/python"),"-m","pytest","-q","-p","no:cacheprovider","--rootdir=.","tests"],cwd=d,capture_output=True,text=True)
    print(k,m,"hidden:",r.stdout.strip().splitlines()[-1],"| visible:",v.stdout.strip().splitlines()[-1]); shutil.rmtree(d)
