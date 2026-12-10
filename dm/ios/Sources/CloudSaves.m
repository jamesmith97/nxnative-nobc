// See CloudSaves.h.

#import "CloudSaves.h"

static NSString *const kCloudSaves = @"cloudSavesBookmark";

// Keep the exact URL whose scope was opened. The host writes there after every save, so keep
// access until the launcher changes the folder or the process exits.
static NSURL *opened = nil;

static void close_scope(void) {
    [opened stopAccessingSecurityScopedResource];
    opened = nil;
}

static NSData *fresh_bookmark(NSURL *url) {
    // The picker grants a security scope that lasts while it is held: the bookmark is written with
    // the scope on. One written without it reads back on this run and resolves to nothing from the
    // next launch on.
    BOOL scoped = [url startAccessingSecurityScopedResource];
    NSData *bookmark = [url bookmarkDataWithOptions:0 includingResourceValuesForKeys:nil relativeToURL:nil error:nil];
    if (scoped) [url stopAccessingSecurityScopedResource];
    return bookmark;
}

NSString *dm_cloud_saves_path(BOOL *stale) {
    if (stale) *stale = NO;
    NSData *bookmark = [NSUserDefaults.standardUserDefaults dataForKey:kCloudSaves];
    if (bookmark.length == 0) {
        close_scope();
        return nil;
    }
    BOOL isStale = NO;
    NSError *error = nil;
    NSURL *url = [NSURL URLByResolvingBookmarkData:bookmark options:0 relativeToURL:nil bookmarkDataIsStale:&isStale error:&error];
    if (!url) {
        close_scope();
        // A re-signed build gets a bookmark the system will not resolve for it. Keep the data, the
        // player may install the same signature again, and let the launcher ask for a new pick.
        fprintf(stderr, "boot: ไม่สามารถเปิดบุ๊กมาร์กโฟลเดอร์เซฟบนคลาวด์ที่เลือกได้ (%s)\n", error.localizedDescription.UTF8String ?: "ไม่ทราบสาเหตุ");
        if (stale) *stale = YES;
        return nil;
    }
    if (opened && ![opened.path isEqualToString:url.path]) close_scope();
    if (!opened) {
        if (![url startAccessingSecurityScopedResource]) {
            fprintf(stderr, "boot: ไม่สามารถเข้าถึงโฟลเดอร์เซฟบนคลาวด์ที่เลือกได้ (%s)\n", url.path.UTF8String ?: "?");
            if (stale) *stale = YES;
            return nil;
        }
        opened = url;
    }
    if (isStale) {
        // The system still resolves it but asks for a rewrite. Same signature, so a fresh bookmark sticks.
        NSData *again = fresh_bookmark(url);
        if (again) [NSUserDefaults.standardUserDefaults setObject:again forKey:kCloudSaves];
        if (stale) *stale = YES;
    }
    return url.path;
}

BOOL dm_store_cloud_saves(NSURL *url) {
    NSData *bookmark = fresh_bookmark(url);
    NSError *error = nil;
    NSURL *back = nil;
    if (bookmark) back = [NSURL URLByResolvingBookmarkData:bookmark options:0 relativeToURL:nil bookmarkDataIsStale:nil error:&error];
    if (!bookmark || !back) {
        // A bookmark that cannot come back is not saved as if it were good.
        fprintf(stderr, "[RED] ไม่สามารถบันทึกบุ๊กมาร์กของ %s: %s\n", url.path.UTF8String ?: "?",
                error.localizedDescription.UTF8String ?: (bookmark ? "บุ๊กมาร์กไม่สามารถเปิดได้อีกครั้ง" : "ไม่มีข้อมูลบุ๊กมาร์ก"));
        return NO;
    }
    [NSUserDefaults.standardUserDefaults setObject:bookmark forKey:kCloudSaves];
    close_scope();
    fprintf(stderr, "launcher: ตั้งค่าโฟลเดอร์เซฟบนคลาวด์เป็น %s\n", url.path.UTF8String ?: "?");
    return YES;
}

void dm_clear_cloud_saves(void) {
    [NSUserDefaults.standardUserDefaults removeObjectForKey:kCloudSaves];
    close_scope();
}

void dm_cloud_saves_env(void) {
    static BOOL fromPick;   // DM_SAVE_SYNC is the one this set, not an env file's
    if (getenv("DM_SAVE_SYNC") && !fromPick) return;
    BOOL stale = NO;
    NSString *folder = dm_cloud_saves_path(&stale);
    if (stale && !folder) fprintf(stderr, "boot: ต้องเลือกโฟลเดอร์เซฟบนคลาวด์อีกครั้ง; ปิดการซิงก์เซฟบนคลาวด์แล้ว\n");
    if (folder.length) {
        setenv("DM_SAVE_SYNC", folder.fileSystemRepresentation, 1); fromPick = YES;
        fprintf(stderr, "boot: ซิงก์เซฟผ่าน %s\n", folder.fileSystemRepresentation);
    } else if (fromPick) { unsetenv("DM_SAVE_SYNC"); fromPick = NO; }
}
