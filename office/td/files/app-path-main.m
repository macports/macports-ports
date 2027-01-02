// main.m from sindresorhus/app-path v4.0.0 (MIT), rewritten without clang-only syntax
#import <AppKit/AppKit.h>

int main() {
	NSAutoreleasePool *pool = [[NSAutoreleasePool alloc] init];
	NSWorkspace *workspace = [NSWorkspace sharedWorkspace];
	NSArray *args = [[NSProcessInfo processInfo] arguments];

	if ([args count] == 1) {
		return 1;
	}

	NSString *ret;
	NSString *app = [args objectAtIndex:1];

	if ([app rangeOfString:@"."].location != NSNotFound) {
		ret = [workspace absolutePathForAppBundleWithIdentifier:app];
	} else {
		ret = [workspace fullPathForApplication:app];
	}

	if (!ret) {
		return 2;
	}

	puts([ret UTF8String]);
	[pool drain];
	return 0;
}
