#ifndef NEPALI_ENGINE_H
#define NEPALI_ENGINE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct NepaliState NepaliState;
typedef struct NepaliLearning NepaliLearning;

enum NepaliKey {
    NI_CHARACTER, NI_BACKSPACE, NI_NEXT, NI_PREVIOUS, NI_ACCEPT,
    NI_KEEP_ROMAN, NI_BOUNDARY, NI_TOGGLE, NI_CANCEL
};

NepaliLearning *ni_learning_new(const char *path);
void ni_learning_free(NepaliLearning *learning);
NepaliState *ni_new(const NepaliLearning *learning, const char *alias_path);
void ni_free(NepaliState *state);

bool ni_key(NepaliState *state, uint32_t action, uint32_t character);
bool ni_choose(NepaliState *state, size_t index);
const char *ni_commit(const NepaliState *state);
const char *ni_roman(const NepaliState *state);
const char *ni_candidates(const NepaliState *state);
size_t ni_selected(const NepaliState *state);
bool ni_nepali(const NepaliState *state);

#ifdef __cplusplus
}
#endif
#endif
