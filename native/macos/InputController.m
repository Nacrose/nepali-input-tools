#import <Cocoa/Cocoa.h>
#import <Carbon/Carbon.h>
#import <InputMethodKit/InputMethodKit.h>

#include "../nepali_engine.h"

static NSRange NoReplacement(void) { return NSMakeRange(NSNotFound, 0); }
static NSString *FromUTF8(const char *text) { return [NSString stringWithUTF8String:text] ?: @""; }

@interface NepaliInputController : IMKInputController
@end

@implementation NepaliInputController {
    NepaliState *_state;
    IMKCandidates *_panel;
    BOOL _marked;
}

- (instancetype)initWithServer:(IMKServer *)server delegate:(id)delegate client:(id)client {
    self = [super initWithServer:server delegate:delegate client:client];
    if (self) {
        // Keep only live composition state in the native keyboard.
        NepaliLearning *learning = ni_learning_new(NULL);
        _state = ni_new(learning, NULL);
        ni_learning_free(learning);
        _panel = [[IMKCandidates alloc] initWithServer:server panelType:kIMKSingleColumnScrollingCandidatePanel];
        NSFont *font = [NSFont fontWithName:@"Kalimati" size:17] ?: [NSFont systemFontOfSize:17];
        [_panel setAttributes:@{ NSFontAttributeName: font }];
    }
    return self;
}

- (void)dealloc {
    if (_state) ni_free(_state);
}

- (NSArray *)candidates:(id)sender {
    NSString *choices = FromUTF8(ni_candidates(_state));
    return choices.length ? [choices componentsSeparatedByString:@"\n"] : @[];
}

- (void)clearMarkedText:(id<IMKTextInput>)client {
    if (_marked) {
        [client setMarkedText:@"" selectionRange:NSMakeRange(0, 0) replacementRange:NoReplacement()];
        _marked = NO;
    }
}

- (void)presentToClient:(id<IMKTextInput>)client {
    NSString *committed = FromUTF8(ni_commit(_state));
    if (committed.length) {
        [client insertText:committed replacementRange:NoReplacement()];
        _marked = NO;
    }
    NSString *roman = FromUTF8(ni_roman(_state));
    if (!roman.length) {
        [self clearMarkedText:client];
        [_panel hide];
        return;
    }
    [client setMarkedText:roman selectionRange:NSMakeRange(roman.length, 0)
          replacementRange:NoReplacement()];
    _marked = YES;
    [_panel updateCandidates];
    [_panel show:kIMKLocateCandidatesBelowHint];

    NSArray *choices = [self candidates:client];
    NSUInteger selected = ni_selected(_state);
    if (selected < choices.count) {
        NSUInteger identifier = [_panel candidateStringIdentifier:choices[selected]];
        [_panel selectCandidateWithIdentifier:identifier];
    }
}

- (void)candidateSelected:(NSAttributedString *)candidate {
    NSUInteger index = [[self candidates:nil] indexOfObject:candidate.string];
    if (index != NSNotFound && ni_choose(_state, index)) [self presentToClient:[self client]];
}

- (void)deactivateServer:(id)sender {
    ni_key(_state, NI_CANCEL, 0);
    [self clearMarkedText:sender];
    [_panel hide];
    [super deactivateServer:sender];
}

- (void)commitComposition:(id)sender {
    if (ni_key(_state, NI_ACCEPT, 0)) [self presentToClient:sender];
}

- (BOOL)handleEvent:(NSEvent *)event client:(id)sender {
    if (event.type != NSEventTypeKeyDown) return NO;

    NSEventModifierFlags modifiers = event.modifierFlags;
    uint32_t action = NI_CHARACTER;
    uint32_t character = 0;
    if ((modifiers & (NSEventModifierFlagControl | NSEventModifierFlagShift)) ==
            (NSEventModifierFlagControl | NSEventModifierFlagShift) &&
        !(modifiers & (NSEventModifierFlagCommand | NSEventModifierFlagOption)) &&
        event.keyCode == kVK_Space) {
        action = NI_TOGGLE;
    } else if (modifiers & (NSEventModifierFlagControl | NSEventModifierFlagCommand | NSEventModifierFlagOption)) {
        action = NI_CANCEL;
    } else {
        switch (event.keyCode) {
            case kVK_Delete: action = NI_BACKSPACE; break;
            case kVK_DownArrow: action = NI_NEXT; break;
            case kVK_UpArrow: action = NI_PREVIOUS; break;
            case kVK_Return:
            case kVK_ANSI_KeypadEnter: action = NI_ACCEPT; break;
            case kVK_Escape: action = NI_KEEP_ROMAN; break;
            case kVK_LeftArrow:
            case kVK_RightArrow:
            case kVK_Tab:
            case kVK_Home:
            case kVK_End:
            case kVK_ForwardDelete: action = NI_BOUNDARY; break;
            default: {
                NSString *characters = event.characters;
                if (characters.length != 1) {
                    action = NI_CANCEL;
                } else {
                    character = [characters characterAtIndex:0];
                    if (character < 32 || character > 126) action = NI_BOUNDARY;
                }
                break;
            }
        }
    }

    BOOL consumed = ni_key(_state, action, character);
    if (consumed || _marked || *ni_commit(_state)) [self presentToClient:sender];
    return consumed;
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSBundle *bundle = NSBundle.mainBundle;
        IMKServer *server = [[IMKServer alloc]
            initWithName:[bundle objectForInfoDictionaryKey:@"InputMethodConnectionName"]
            bundleIdentifier:bundle.bundleIdentifier];
        if (!server) return 1;
        [NSApplication.sharedApplication run];
        (void)server;
    }
    return 0;
}
