// SPDX-License-Identifier: GPL-2.0-only
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <errno.h>
#define BIT(n) (1U << (n))
#define CCC_ERASE BIT(5)
#define EXT_CSD_SEC_ER_EN BIT(0)
#define EXT_CSD_SEC_GB_CL_EN BIT(4)
#define EXT_CSD_SEC_SANITIZE BIT(6)
#define MMC_DISCARD_FEATURE BIT(0)
#define MMC_ERASE_ARG 0
#define SD_ERASE_ARG 0
#define SD_DISCARD_ARG 1
#define MMC_TRIM_ARG 1
#define MMC_SECURE_ERASE_ARG 0x80000000U
#define MMC_SECURE_ARGS 0x80000000U
#define MMC_TRIM_OR_DISCARD_ARGS 0x8003U
#define MMC_ERASE_TIMEOUT_MS 1000
static void pr_debug_stub(const char *format, ...) { (void)format; }
#define pr_debug(...) pr_debug_stub(__VA_ARGS__)
#define mmc_hostname(h) "test"
typedef uint64_t sector_t;
struct mmc_host { unsigned int max_busy_timeout; };
struct mmc_card {
    struct mmc_host *host;
    unsigned int type, quirks, erase_size, pref_erase;
    bool eg_boundary;
    struct { unsigned int cmdclass; } csd;
    struct { unsigned int sec_feature_support, feature_support, erase_group_def; } ext_csd;
};
#define mmc_card_mmc(c) ((c)->type == 0)
#define mmc_card_sd(c) ((c)->type == 1)
static unsigned int erase_calls, align_calls, calculation_calls;
static bool is_trim_arg(unsigned int arg) { return arg & 0x8003U; }
static unsigned int mmc_sector_mod(sector_t value, unsigned int size) { return value % size; }
static unsigned int mmc_align_erase_size(struct mmc_card *card, sector_t *from, sector_t *to, unsigned int nr)
{
    assert(!(*from % card->erase_size) && !(*to % card->erase_size));
    assert(*to-*from == nr);
    align_calls++;
    return nr;
}
static int mmc_do_erase(struct mmc_card *card, sector_t from, sector_t to, unsigned int arg)
{
    (void)card; (void)arg;
    assert(from == 0 && to == 127);
    erase_calls++;
    return 0;
}
static unsigned int mmc_do_calc_max_discard(struct mmc_card *card, unsigned int arg)
{
    (void)card;
    calculation_calls++;
    assert(arg == MMC_ERASE_ARG || arg == MMC_TRIM_ARG);
    return arg == MMC_ERASE_ARG ? 1024 : 512;
}
#include "emmc-capabilities-functions.h"
int main(void)
{
    struct mmc_host host = {0};
    struct mmc_card card = { .host=&host, .erase_size=128, .pref_erase=128,
                            .csd={CCC_ERASE},
                            .ext_csd={EXT_CSD_SEC_ER_EN|EXT_CSD_SEC_GB_CL_EN|EXT_CSD_SEC_SANITIZE,
                                      MMC_DISCARD_FEATURE,1} };
    assert(mmc_card_can_erase(&card) && mmc_card_can_trim(&card));
    assert(mmc_card_can_discard(&card) && mmc_card_can_sanitize(&card));
    assert(mmc_card_can_secure_erase_trim(&card));
    assert(mmc_calc_max_discard(&card) == 512 && calculation_calls == 2);
    assert(mmc_erase(&card,0,128,MMC_ERASE_ARG) == 0 && erase_calls == 1 && align_calls == 1);
    erase_calls=align_calls=calculation_calls=0;
    card.quirks=MMC_QUIRK_NO_MMC_ERASE;
    assert(!mmc_card_can_erase(&card) && !mmc_card_can_trim(&card));
    assert(!mmc_card_can_discard(&card) && !mmc_card_can_sanitize(&card));
    assert(!mmc_card_can_secure_erase_trim(&card));
    assert(mmc_calc_max_discard(&card) == 0 && !calculation_calls);
    for (unsigned int arg=0; arg<2; arg++)
        assert(mmc_erase(&card,0,128,arg) == -EOPNOTSUPP);
    assert(mmc_erase(&card,0,128,MMC_SECURE_ERASE_ARG) == -EOPNOTSUPP);
    assert(!erase_calls && !align_calls);
    // The cache quirk does not suppress otherwise supported erase operations.
    card.quirks=MMC_QUIRK_NO_MMC_CACHE;
    assert(mmc_card_can_erase(&card) && mmc_card_can_trim(&card));
    assert(mmc_erase(&card,0,128,MMC_ERASE_ARG) == 0);
    card.quirks=MMC_QUIRK_TRIM_BROKEN;
    assert(mmc_card_can_erase(&card) && !mmc_card_can_trim(&card));
    card.quirks=MMC_QUIRK_SEC_ERASE_TRIM_BROKEN;
    assert(mmc_card_can_erase(&card) && !mmc_card_can_secure_erase_trim(&card));
    // Unaffected SD cards retain their original capability/erase path.
    card.type=1; card.quirks=0; card.ext_csd.sec_feature_support=0;
    assert(mmc_card_can_erase(&card) && !mmc_card_can_trim(&card));
    assert(mmc_calc_max_discard(&card) == 1024);
    assert(mmc_erase(&card,0,128,SD_ERASE_ARG) == 0);
    card.erase_size=0;
    assert(!mmc_card_can_erase(&card));
    assert(mmc_erase(&card,0,128,SD_ERASE_ARG) == -EOPNOTSUPP);
    return 0;
}
