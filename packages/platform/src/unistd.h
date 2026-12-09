/* Linux libc ABI declarations used by the package publisher. */
int renameat2(int olddirfd, const char *oldpath, int newdirfd, const char *newpath, unsigned int flags);
int mkdir(const char *pathname, unsigned int mode);
