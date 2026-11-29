/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
typedef uint32_t __le32;
typedef uint64_t dma_addr_t;
typedef int spinlock_t;
#define __iomem
#define BIT(n) (1U << (n))
#define GENMASK(h,l) ((~0U << (l)) & (~0U >> (31-(h))))
#define PAGE_SIZE 4096
#define U32_MAX UINT32_MAX
#define cpu_to_le32(v) (v)
#define MMC_DATA_WRITE 256
#define MMC_DATA_READ 512
#define MMC_DATA_DAT_TAG BIT(13)
#define MMC_DATA_REL_WR BIT(12)
#define MMC_DATA_QBR BIT(10)
#define MMC_DATA_PRIO BIT(11)
#define MMC_DATA_FORCED_PRG BIT(14)
#define MMC_RSP_PRESENT 1
#define MMC_RSP_136 2
#define MMC_RSP_CRC 4
#define MMC_RSP_R1 (MMC_RSP_PRESENT | MMC_RSP_CRC)
#define MMC_CMD_AC 0
#define MMC_GO_IDLE_STATE 0
#define MMC_SWITCH 6
#define MMC_SEND_EXT_CSD 8
#define MMC_STOP_TRANSMISSION 12
#define MMC_SEND_STATUS 13
#define MMC_READ_SINGLE_BLOCK 17
#define MMC_READ_MULTIPLE_BLOCK 18
#define MMC_SET_BLOCK_COUNT 23
#define MMC_WRITE_BLOCK 24
#define MMC_WRITE_MULTIPLE_BLOCK 25
#define MMC_SWITCH_MODE_WRITE_BYTE 3
#define EXT_CSD_CMD_SET_NORMAL 1
#define EXT_CSD_CACHE_CTRL 33
#define EXT_CSD_DATA_SECTOR_SIZE 61
#define EXT_CSD_ERASE_GROUP_DEF 175
#define EXT_CSD_PART_CONFIG 179
#define EXT_CSD_PART_CONFIG_ACC_MASK 7
#define EXT_CSD_SEC_CNT 212
#define EXT_CSD_POWER_OFF_NOTIFICATION 34
#define EXT_CSD_POWER_ON 1
#define EXT_CSD_POWER_OFF_LONG 3
#define MMC_STATE_READONLY BIT(1)
#define MMC_QUIRK_BROKEN_HPI BIT(13)
#define MMC_QUIRK_NO_MMC_CACHE BIT(21)
#define MMC_QUIRK_NO_MMC_ERASE BIT(22)
#define R1_STATUS(s) ((s) & 0xfff9a000U)
#define R1_CURRENT_STATE(s) (((s) >> 9) & 15)
#define R1_STATE_TRAN 4
#define R1_STATE_PRG 7
#define R1_CARD_IS_LOCKED BIT(25)
#define R1_SWITCH_ERROR BIT(7)
#define R1_UNDERRUN BIT(18)
#define R1_OVERRUN BIT(17)
#define READY ((4 << 9) | BIT(8))
#define mmc_card_mmc(c) ((c)->type == 0)
#define mmc_card_readonly(c) ((c)->state & MMC_STATE_READONLY)
#define mmc_card_set_readonly(c) ((c)->state |= MMC_STATE_READONLY)
#define mmc_card_is_blockaddr(c) ((c)->blockaddr)
#define mmc_ready_for_data(s) (((s) & BIT(8)) && R1_CURRENT_STATE(s) == 4)
#define MMC_BUS_WIDTH_1 0
#define MMC_POWER_OFF 0

struct device { int unused; };
struct clk { int unused; };
struct regmap { int unused; };
struct work_struct { int unused; };
struct delayed_work { struct work_struct work; bool pending; unsigned long delay; };
struct scatterlist { void *ptr; unsigned int length; };
struct mmc_data {
    unsigned int flags, blksz, blocks, bytes_xfered, sg_len;
    struct scatterlist *sg;
    struct mmc_command *stop;
    int error;
};
struct mmc_command { u32 opcode, arg, flags, resp[4]; struct mmc_data *data; int error; };
struct mmc_request { struct mmc_command *cmd, *stop, *sbc; struct mmc_data *data; };
struct mmc_card {
    u32 raw_cid[4], type, state, quirks, rca;
    bool blockaddr;
    struct { u32 sectors, part_config, cache_ctrl; } ext_csd;
};
struct mmc_host { struct mmc_card *card; void *priv; };
#define mmc_priv(m) ((m)->priv)
#define container_of(p,t,m) ((t *)((char *)(p) - offsetof(t,m)))
#define for_each_sg(list,sg,n,i) for ((i)=0,(sg)=(list); (i)<(int)(n); (i)++,(sg)++)
#define spin_lock_irqsave(lock,flags) ((void)(lock),(flags)=0)
#define spin_unlock_irqrestore(lock,flags) ((void)(lock),(void)(flags))
#define dev_dbg(...) ((void)0)
#define dev_err(...) ((void)0)
#define dev_warn_ratelimited(...) do { } while (0)
#define dev_warn(...) ((void)0)
#define dmb(x) ((void)0)
#define dma_rmb() ((void)0)
#define wmb() ((void)0)
#define fallthrough __attribute__((fallthrough))
static unsigned long jiffies;
#define msecs_to_jiffies(n) (n)
#define time_before(a,b) ((long)((a)-(b)) < 0)
#define time_after_eq(a,b) (!time_before(a,b))
static void *system_percpu_wq;
static bool write_enable = true;
static bool full_user_write;
static char *scratch_cid = "150100384754463452067cbd8cc79813";
static unsigned long long user_sectors = 15269888, scratch_start = 100, scratch_sectors = 16;

#include "emmc-rw-registers.h"

static unsigned char registers[0x500], bounce[PAGE_SIZE], input[PAGE_SIZE], media[PAGE_SIZE];
static struct em_desc descriptors[EM_NR_DESC];
static unsigned int commands[32], command_count, report_count, hardware_writes;
static unsigned int read_copies, write_copies, barriers, syncs, frees;
static bool dma_published, copy_fault, sync_fault, reset_fault, bmod_fault;
static u32 status_response = READY;

static u32 readl(const void *address)
{
    u32 value;
    memcpy(&value, address, sizeof(value));
    return value;
}
static void put_register(unsigned int reg, u32 value) { memcpy(registers + reg, &value, 4); }
static void writel(u32 value, void *address)
{
    unsigned int reg = (unsigned char *)address - registers;
    hardware_writes++;
    if (reg == EM_ISR) { /* Realtek clear/set write semantics */
        u32 old = readl(address);
        put_register(reg, value & ISR_WRITE_DATA ? old | (value & ~ISR_WRITE_DATA) : old & ~value);
    } else if (reg == EM_RINTSTS || reg == EM_IDSTS) {
        put_register(reg, readl(address) & ~value);
    } else if (reg == EM_CTRL && !reset_fault) {
        put_register(reg, value & ~CTRL_RESETS);
    } else if (reg == EM_BMOD && !bmod_fault) {
        put_register(reg, value & ~BMOD_SWR);
    } else {
        put_register(reg, value);
    }
    if (reg == EM_DBADDR || (reg == EM_BMOD && value == BMOD_DE))
        assert(dma_published && barriers && syncs);
    if (reg == EM_CMD) {
        assert(command_count < 32);
        commands[command_count++] = value & 63;
        if ((value & 63) == MMC_SEND_STATUS) {
            assert(!(value & (CMD_DAT_EXP | CMD_PRV_DAT_WAIT)));
            put_register(EM_RESP0, status_response);
        }
    }
}
static int regmap_write(struct regmap *map, u32 reg, u32 value)
{
    (void)map; (void)value;
    assert(reg == SB2_SYNC && barriers);
    syncs++;
    if (sync_fault) return -EIO;
    dma_published = true;
    return 0;
}
#define dma_wmb() (barriers++)
#define readl_poll_timeout_atomic(addr,val,condition,delay,timeout) \
    ((void)(delay),(void)(timeout),(val)=readl(addr),(condition)?0:-ETIMEDOUT)
#define read_poll_timeout_atomic(fn,val,condition,delay,timeout,sleep,...) \
    ((void)(delay),(void)(timeout),(void)(sleep),(val)=fn(__VA_ARGS__),(condition)?0:-ETIMEDOUT)
static int mod_delayed_work(void *queue, struct delayed_work *work, unsigned long delay)
{
    (void)queue;
    work->pending = true; work->delay = delay;
    return 0;
}
static void cancel_delayed_work(struct delayed_work *work) { work->pending = false; }
static void mmc_request_done(struct mmc_host *mmc, struct mmc_request *mrq)
{
    (void)mmc; (void)mrq;
    report_count++;
}
static void dma_free_coherent(struct device *dev, unsigned int bytes, void *buffer, dma_addr_t dma)
{
    (void)dev; (void)bytes; (void)buffer; (void)dma;
    frees++;
}
static unsigned int copy_sg(struct scatterlist *sg, unsigned int count, void *buffer, unsigned int bytes, bool read)
{
    unsigned int done = 0;
    if (copy_fault) return 0;
    for (unsigned int i = 0; i < count && done < bytes; i++) {
        unsigned int n = sg[i].length < bytes-done ? sg[i].length : bytes-done;
        if (read) memcpy(sg[i].ptr, (char *)buffer+done, n);
        else memcpy((char *)buffer+done, sg[i].ptr, n);
        done += n;
    }
    return done;
}
static unsigned int sg_copy_to_buffer(struct scatterlist *sg, unsigned int count, void *buffer, unsigned int bytes)
{
    write_copies++;
    return copy_sg(sg, count, buffer, bytes, false);
}
static unsigned int sg_copy_from_buffer(struct scatterlist *sg, unsigned int count, void *buffer, unsigned int bytes)
{
    read_copies++;
    return copy_sg(sg, count, buffer, bytes, true);
}
static u32 get_unaligned_le32(const void *p)
{
    const u8 *b = p;
    return b[0] | (u32)b[1]<<8 | (u32)b[2]<<16 | (u32)b[3]<<24;
}

#include "emmc-rw-functions.h"

static void advance(struct em_host *h, u32 interrupts, bool timeout)
{
    em_advance(h, interrupts, timeout);
    em_unlock_and_report(h, 0);
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    int scenario = atoi(argv[1]);
    struct mmc_card card = { .raw_cid={0x15010038,0x47544634,0x52067cbd,0x8cc79813},
                            .blockaddr=true, .rca=1, .ext_csd={15269888,0,0} };
    struct mmc_host mmc = { .card=&card };
    struct em_host h = { .mmc=&mmc, .base=registers, .bounce=bounce, .bounce_dma=0x100000,
                         .desc=descriptors, .desc_dma=0x200000, .write_qualified=true };
    mmc.priv = &h;
    for (unsigned int i=0; i<PAGE_SIZE; i++) input[i] = (i*31+7)%251;
    struct scatterlist sg[2] = {{input,PAGE_SIZE},{input+2048,2048}};
    struct mmc_data data = { .flags=MMC_DATA_WRITE, .blksz=512, .blocks=8, .sg=sg, .sg_len=1, .bytes_xfered=123 };
    struct mmc_command cmd = { .opcode=25, .arg=100, .flags=MMC_RSP_R1, .data=&data };
    struct mmc_command stop = { .opcode=12, .flags=MMC_RSP_R1 }, sbc = { .opcode=23, .arg=8, .flags=MMC_RSP_R1 };
    struct mmc_request mrq = { .cmd=&cmd, .data=&data, .stop=&stop };
    data.stop = &stop;
    bool reject = false, fault = false, read = false;

    if (scenario >= 48 && scenario <= 59) {
        em_init_card(&mmc, &card);
        assert(!h.write_qualified && mmc_card_readonly(&card) && em_ro(&mmc));
        assert(card.quirks & MMC_QUIRK_NO_MMC_CACHE);
        assert(card.quirks & MMC_QUIRK_NO_MMC_ERASE);
        u32 sectors = 15269888;
        memcpy(bounce+EXT_CSD_SEC_CNT, &sectors, 4);
        switch (scenario) {
        case 48: break;
        case 49: card.raw_cid[0]++; break;
        case 50: user_sectors--; break;
        case 51: bounce[EXT_CSD_PART_CONFIG]=1; break;
        case 52: bounce[EXT_CSD_CACHE_CTRL]=1; break;
        case 53: bounce[EXT_CSD_DATA_SECTOR_SIZE]=1; break;
        case 54: scratch_start=0; break;
        case 55: scratch_sectors=0; break;
        case 56: scratch_cid=NULL; break;
        case 57: scratch_cid="150100384754463452067cbd8cc7981z"; break;
        case 58: card.type=1; break;
        case 59: write_enable=false; break;
        }
        em_qualify_ext_csd(&h);
        assert(h.write_qualified == (scenario==48));
        assert(em_ro(&mmc) == (scenario!=48));
        em_init_card(&mmc, &card); /* resume/reinit cannot reuse the qualification */
        assert(!h.write_qualified && mmc_card_readonly(&card));
        return 0;
    }
    if (scenario >= 60 && scenario <= 63) {
        mrq.data=NULL; mrq.stop=NULL; cmd.data=NULL;
        cmd.opcode=MMC_SWITCH;
        cmd.arg=(3U<<24) | (EXT_CSD_POWER_OFF_NOTIFICATION<<16) | ((scenario-59)<<8) | 1;
        assert(em_allowed(&h,&mrq) == (scenario!=63));
        if (scenario==63) return 0;
        em_request(&mmc,&mrq);
        put_register(EM_RESP0,READY); advance(&h,INT_CD,false);
        assert(report_count==1 && command_count==1 && !cmd.error);
        cmd.arg=(3U<<24) | (EXT_CSD_CACHE_CTRL<<16) | (1<<8) | 1;
        assert(!em_allowed(&h,&mrq));
        em_request(&mmc,&mrq);
        assert(cmd.error==-EBADMSG && command_count==1);
        return 0;
    }
    switch (scenario) {
    case 0: break;
    case 1: cmd.opcode=24; data.blocks=1; sg[0].length=512; mrq.stop=data.stop=NULL; break;
    case 2: mrq.sbc=&sbc; break;
    case 3: cmd.arg=108; break; /* exact right edge */
    case 4: sg[0].length=2048; data.sg_len=2; break;
    case 5: data.flags=MMC_DATA_READ; cmd.opcode=18; read=true; break;
    case 6: data.flags=MMC_DATA_READ; cmd.opcode=17; data.blocks=1; sg[0].length=512; mrq.stop=data.stop=NULL; read=true; break;
    case 7: write_enable=false; reject=true; break;
    case 8: card.raw_cid[0]++; reject=true; break;
    case 9: card.ext_csd.sectors--; reject=true; break;
    case 10: scratch_start=0; reject=true; break;
    case 11: scratch_sectors=0; reject=true; break;
    case 12: scratch_start=UINT64_MAX; reject=true; break;
    case 13: scratch_sectors=UINT64_MAX; reject=true; break;
    case 14: cmd.arg=99; reject=true; break;
    case 15: cmd.arg=109; reject=true; break;
    case 16: cmd.arg=UINT32_MAX; reject=true; break;
    case 17: data.blocks=0; reject=true; break;
    case 18: data.blocks=9; reject=true; break;
    case 19: data.blksz=1024; reject=true; break;
    case 20: data.flags|=MMC_DATA_READ; reject=true; break;
    case 21: card.blockaddr=false; reject=true; break;
    case 22: mmc.card=NULL; reject=true; break;
    case 23: sg[0].length--; reject=true; break;
    case 24: copy_fault=true; reject=true; break;
    case 25: sbc.arg=8|BIT(31); mrq.sbc=&sbc; reject=true; break;
    case 26: stop.arg=1; reject=true; break;
    case 27: card.ext_csd.cache_ctrl=1; reject=true; break;
    case 28: card.ext_csd.part_config=1; reject=true; break;
    case 29: cmd.data=NULL; reject=true; break;
    case 30: data.sg_len=0; reject=true; break;
    case 31: mrq.stop=data.stop=NULL; reject=true; break;
    case 32: h.failed=true; reject=true; break;
    case 33: reset_fault=true; fault=true; break;
    case 34: bmod_fault=true; fault=true; break;
    case 35: sync_fault=true; reject=true; break;
    case 36: case 37: case 38: case 39: case 40: case 41: case 42: case 43:
    case 44: case 45: case 46: case 47: fault=true; break;
    case 64: case 65: case 66: mrq.sbc=&sbc; fault=true; break;
    case 67: fault=true; break;
    case 68: case 69: break;
    case 70: sg[0].length=PAGE_SIZE+1; reject=true; break;
    case 71: data.flags=MMC_DATA_READ; cmd.opcode=18; sg[0].length--; reject=true; break;
    case 72: cmd.opcode=24; reject=true; break;
    case 73: data.stop=NULL; reject=true; break;
    case 74: user_sectors=(unsigned long long)UINT32_MAX+1; reject=true; break;
    case 75: card.state=MMC_STATE_READONLY; reject=true; break;
    case 76: h.write_qualified=false; reject=true; break;
    case 77: case 78: fault=true; break;
    case 79: data.flags=MMC_DATA_READ; cmd.opcode=8; cmd.arg=0;
             data.blocks=1; sg[0].length=512; mrq.stop=data.stop=NULL;
             h.init_card=&card; read=true; break;
    case 80: scratch_start=user_sectors-8; scratch_sectors=8;
             cmd.arg=scratch_start; break;
    case 81: scratch_start=user_sectors-8; scratch_sectors=9; reject=true; break;
    case 82: mrq.sbc=&sbc; sg[0].length--; reject=true; break;
    case 83: stop.opcode=13; reject=true; break;
    case 84: sbc.opcode=12; mrq.sbc=&sbc; reject=true; break;
    case 85: data.flags=MMC_DATA_READ; cmd.opcode=18; mrq.sbc=&sbc; read=true; break;
    case 86: data.flags=MMC_DATA_READ; cmd.opcode=18; read=true; fault=true; break;
    case 87: mrq.sbc=&sbc; data.blocks=1; sg[0].length=512; sbc.arg=1; break;
    case 88: cmd.flags=0; reject=true; break;
    case 89: cmd.flags|=MMC_RSP_136; reject=true; break;
    case 90: sbc.flags=0; mrq.sbc=&sbc; reject=true; break;
    case 91: stop.flags=0; reject=true; break;
    case 92: full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=0; break;
    case 93: full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=user_sectors-8; break;
    case 94: full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=user_sectors-7; reject=true; break;
    case 95: full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=user_sectors; reject=true; break;
    case 96: full_user_write=true; reject=true; break; /* conflicting scratch parameters */
    case 97: full_user_write=true; scratch_start=scratch_sectors=0; card.raw_cid[0]++; reject=true; break;
    case 98: full_user_write=true; scratch_start=scratch_sectors=0; card.ext_csd.sectors--; reject=true; break;
    case 99: data.flags=MMC_DATA_READ; cmd.opcode=18; read=true; fault=true; break;
    case 100: fault=true; break; /* extra bytes are not an exact completion */
    case 101: full_user_write=true; scratch_start=scratch_sectors=0; write_enable=false; reject=true; break;
    case 102: full_user_write=true; scratch_start=scratch_sectors=0; user_sectors=0; reject=true; break;
    case 103: full_user_write=true; scratch_start=scratch_sectors=0; card.ext_csd.cache_ctrl=1; reject=true; break;
    case 104: data.flags|=MMC_DATA_DAT_TAG; full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=2048; break;
    case 105: data.flags|=MMC_DATA_DAT_TAG; cmd.opcode=24; data.blocks=1; sg[0].length=512; mrq.stop=data.stop=NULL; break;
    case 106: data.flags=MMC_DATA_READ|MMC_DATA_DAT_TAG; cmd.opcode=18; reject=true; break;
    case 107: data.flags|=MMC_DATA_REL_WR; reject=true; break;
    case 108: data.flags|=MMC_DATA_DAT_TAG|MMC_DATA_REL_WR; reject=true; break;
    case 109: data.flags|=MMC_DATA_DAT_TAG; sbc.arg|=BIT(29); mrq.sbc=&sbc; reject=true; break;
    case 110: data.flags|=MMC_DATA_DAT_TAG; copy_fault=true; reject=true; break;
    case 111: data.flags|=MMC_DATA_DAT_TAG; full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=user_sectors-7; reject=true; break;
    case 112: data.flags|=MMC_DATA_DAT_TAG; card.raw_cid[0]++; reject=true; break;
    case 113: data.flags|=MMC_DATA_DAT_TAG; card.ext_csd.cache_ctrl=1; reject=true; break;
    case 114: data.flags|=MMC_DATA_DAT_TAG; full_user_write=true; scratch_start=scratch_sectors=0; cmd.arg=user_sectors-8; break;
    case 115: data.flags|=MMC_DATA_QBR; reject=true; break;
    case 116: data.flags|=MMC_DATA_PRIO; reject=true; break;
    case 117: data.flags|=MMC_DATA_FORCED_PRG; reject=true; break;
    case 118: data.flags|=MMC_DATA_DAT_TAG; cmd.opcode=17; reject=true; break;
    case 119: data.flags|=MMC_DATA_DAT_TAG; mrq.sbc=&sbc; break;
    default: abort();
    }

    unsigned int initial_copies = read_copies;
    em_request(&mmc,&mrq);
    assert(data.bytes_xfered==0);
    if (reject) {
        assert(cmd.error && data.error && report_count==1 && !command_count);
        if (scenario!=23 && scenario!=24 && scenario!=35 && scenario!=110) assert(!hardware_writes);
        if (scenario!=32) assert(!h.failed && !h.dma_active);
        return 0;
    }
    if (scenario==33 || scenario==34) goto failed;
    if (mrq.sbc) {
        assert(commands[0]==23 && command_count==1);
        put_register(EM_RESP0,scenario==64 ? BIT(22) : READY);
        advance(&h,scenario==65 ? INT_RCRC : INT_CD,scenario==66);
        if (scenario>=64 && scenario<=66) {
            assert(fault && h.failed && !h.dma_active && cmd.error && sbc.error && data.error);
            assert(report_count==1 && command_count==1 && !data.bytes_xfered && !write_copies);
            em_request(&mmc,&mrq); assert(report_count==2 && command_count==1);
            em_release_dma(&h); assert(!frees);
            return 0;
        }
        assert(commands[1]==cmd.opcode);
    }
    assert(h.dma_active && !h.failed && barriers==1 && syncs==1);
    assert(descriptors[0].des0 == (DES0_OWN|DES0_CH|DES0_FS|DES0_LD|DES0_DIC));
    assert(descriptors[0].des1==data.blocks*512 && descriptors[0].des2==h.bounce_dma);
    assert(!descriptors[1].des0 && descriptors[0].des3==descriptors[1].des3);
    if (read) {
        assert(!(readl(registers+EM_CMD)&CMD_DAT_WR));
        memcpy(bounce,input,data.blocks*512); memset(input,0,data.blocks*512);
        if (scenario==79) {
            memset(bounce,0,512);
            u32 sectors=15269888; memcpy(bounce+EXT_CSD_SEC_CNT,&sectors,4);
            card.state=MMC_STATE_READONLY; h.write_qualified=false;
        }
    } else {
        assert(readl(registers+EM_CMD)&CMD_DAT_WR);
        assert(write_copies==1 && !memcmp(bounce,input,data.blocks*512));
        memcpy(media,bounce,data.blocks*512);
    }
    put_register(EM_RESP0,scenario==36 ? BIT(26) : READY);
    advance(&h,scenario==37 ? INT_RCRC : INT_CD,scenario==38);
    if (scenario>=36 && scenario<=38) goto failed;
    assert(h.state==ST_DATA && !data.bytes_xfered);
    if (scenario==67) { advance(&h,0,true); goto failed; }
    if (scenario==68 || scenario==69) {
        advance(&h,scenario==68 ? INT_DTO : INT_ACD,false);
        assert(!data.bytes_xfered && !report_count && h.state==ST_DATA);
    }
    if (scenario==86) { advance(&h,INT_DCRC,false); goto failed; }
    put_register(EM_RESP1,scenario==39 ? BIT(22) : READY);
    /* Measured write behavior: DMA_DONE absent, DTO/count still complete. */
    put_register(EM_ISR,read && scenario!=99 ? ISR_DMA_DONE : 0x0c);
    put_register(EM_STATUS,scenario==40 ? BIT(17) : 0); /* FIFO must be empty */
    put_register(EM_TBBCNT,scenario==41 ? data.blocks*512-1 : scenario==100 ? data.blocks*512+1 : data.blocks*512);
    put_register(EM_IDSTS,scenario==42 ? BIT(2) : 0);
    status_response=(7<<9);
    advance(&h,scenario==43 ? INT_DCRC : scenario==68 ? INT_ACD : scenario==69 ? INT_DTO :
                INT_DTO|(mrq.sbc ? 0 : INT_ACD),false);
    if (scenario>=39 && scenario<=43) goto failed;
    if (scenario==99 || scenario==100) goto failed;
    if (!read) {
        assert(h.state==ST_BUSY && !data.bytes_xfered && !report_count);
        assert(commands[command_count-1]==13 && readl(registers+EM_CMDARG)==card.rca<<16);
        assert(h.dma_active && descriptors[0].des0&DES0_OWN);
        /* A stale polling worker must not interrupt an in-flight CMD13. */
        unsigned int in_flight=command_count;
        em_program_poll(&h.program_poll.work);
        assert(command_count==in_flight);
        if (scenario==44) put_register(EM_RESP0,BIT(19)|READY);
        if (scenario==45) put_register(EM_RESP0,6<<9); /* unterminated receive state */
        if (scenario==77) put_register(EM_RESP0,READY|R1_UNDERRUN);
        if (scenario==78) put_register(EM_RESP0,READY|R1_OVERRUN);
        advance(&h,scenario==46 ? INT_RTO : INT_CD,false);
        if (scenario>=44 && scenario<=46) goto failed;
        if (scenario==77 || scenario==78) goto failed;
        assert(h.program_poll.pending && !data.bytes_xfered && !report_count);
        if (scenario==47) {
            jiffies=h.program_deadline;
            em_timeout(&h.timeout.work);
            goto failed;
        }
        /* A stale command timeout must respect the current deadline. */
        em_timeout(&h.timeout.work);
        assert(!report_count && h.timeout.pending);
        jiffies++;
        status_response=READY;
        em_program_poll(&h.program_poll.work);
        assert(!data.bytes_xfered && !report_count);
        advance(&h,INT_CD,false);
    }
    assert(!fault && !cmd.error && !data.error && report_count==1);
    assert(data.bytes_xfered==data.blocks*512 && !h.dma_active && !h.failed);
    assert(h.state==ST_IDLE && !h.mrq && !h.timeout.pending && !h.program_poll.pending);
    assert(read_copies==initial_copies+(read ? 1 : 0));
    if (scenario==79) assert(h.write_qualified && !em_ro(&mmc));
    if (read) assert(!memcmp(input,bounce,data.blocks*512));
    else assert(!memcmp(input,media,data.blocks*512));
    em_release_dma(&h); assert(frees==2);
    em_timeout(&h.timeout.work); em_program_poll(&h.program_poll.work);
    assert(report_count==1); /* canceled workers cannot finish twice */
    return 0;

failed:
    assert(fault && h.failed && h.dma_active && cmd.error && data.error);
    assert(!data.bytes_xfered && report_count==1 && !h.mrq && h.state==ST_IDLE);
    assert(read_copies==initial_copies);
    unsigned int old_commands=command_count, old_writes=hardware_writes;
    unsigned char saved[PAGE_SIZE]; memcpy(saved,bounce,PAGE_SIZE);
    em_request(&mmc,&mrq);
    assert(report_count==2 && command_count==old_commands && hardware_writes==old_writes);
    assert(!memcmp(saved,bounce,PAGE_SIZE) && !data.bytes_xfered && em_ro(&mmc));
    em_release_dma(&h); assert(!frees);
    return 0;
}
