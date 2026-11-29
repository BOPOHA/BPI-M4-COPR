// SPDX-License-Identifier: GPL-2.0-only
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdio.h>
#include <errno.h>
#include <stdlib.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
typedef uint64_t resource_size_t;
#define __iomem
#define BIT(n) (1U << (n))
#define SZ_4K 4096U
#define SZ_32K 32768U
#define SZ_64K 65536U
#define SZ_16M 16777216U
#define SR_WIP BIT(0)
#define SR_WEL BIT(1)
#define SPI_NOR_MAX_ID_LEN 6
#define SNOR_PROTO_1_1_1 0
#define SPINOR_OP_READ 3
#define SPINOR_OP_RDSR 5
#define SPINOR_OP_WREN 6
#define SPINOR_OP_WRDI 4
#define SPINOR_OP_RDID 0x9f
#define SPINOR_OP_RDCR 0x35
#define SPINOR_OP_RDSFDP 0x5a
#define SPINOR_OP_READ_FAST 0x0b
#define SPINOR_OP_PP 2
#define SPINOR_OP_BE_4K 0x20
#define SPINOR_OP_SE 0xd8
struct regmap { int fault; };
struct mutex { bool locked; };
struct spi_nor {
    void *priv, *dev;
    struct { u64 size; } mtd;
    u8 addr_nbytes, read_opcode, read_dummy, program_opcode, erase_opcode;
    unsigned read_proto, write_proto, reg_proto;
};
static u8 flash[SZ_16M], regs[0x2c], status;
static unsigned long jiffies;
static unsigned accesses, programs, erases, busy_reads;
static bool ignore_wren, ignore_program, ignore_erase, stuck_busy, mutation_timeout, sync_fault_after_program;
#define msecs_to_jiffies(x) (x)
#define time_after_eq(a,b) ((long)((a)-(b)) >= 0)
#define mb() ((void)0)
#define dev_err(...) ((void)0)
static void udelay(unsigned n) { (void)n; }
static void usleep_range(unsigned a, unsigned b) { (void)a; (void)b; jiffies++; }
static void mutex_lock(struct mutex *m) { assert(!m->locked); m->locked=true; }
static void mutex_unlock(struct mutex *m) { assert(m->locked); m->locked=false; }
static unsigned opcode(void) { u32 v; memcpy(&v,regs,4); return v; }
static unsigned control(void) { u32 v; memcpy(&v,regs+4,4); return v; }
static int regmap_write(struct regmap *map, unsigned off, unsigned val)
{
    assert(off == 0x20 && val == 0);
    accesses++;
    if (sync_fault_after_program && programs) return -EIO;
    return map->fault;
}
static void put_unaligned_le32(u32 v, void *p)
{
    u8 *b=p; for (unsigned i=0;i<4;i++) b[i]=v>>(8*i);
}
static u32 readl(const void *p)
{
    u32 value=0;
    accesses++;
    if ((uintptr_t)p >= (uintptr_t)regs && (uintptr_t)p+4 <= (uintptr_t)regs+sizeof(regs)) {
        memcpy(&value,p,4); return value;
    }
    assert((uintptr_t)p >= (uintptr_t)flash && (uintptr_t)p+4 <= (uintptr_t)flash+sizeof(flash));
    if (opcode()==SPINOR_OP_RDID) return 0xff1840ef;
    assert(opcode()==SPINOR_OP_READ || opcode()==SPINOR_OP_RDSFDP || opcode()==SPINOR_OP_READ_FAST);
    const u8 *b=p; for(unsigned i=0;i<4;i++) value |= (u32)b[i]<<(8*i);
    return value;
}
static void writel(u32 v, void *p)
{
    assert((uintptr_t)p >= (uintptr_t)regs && (uintptr_t)p+4 <= (uintptr_t)regs+sizeof(regs));
    accesses++; memcpy(p,&v,4);
}
static u8 readb(const void *p)
{
    assert((uintptr_t)p >= (uintptr_t)flash && (uintptr_t)p < (uintptr_t)flash+sizeof(flash));
    accesses++;
    switch(opcode()) {
    case SPINOR_OP_RDSR:
        assert(control()==BIT(4));
        if (stuck_busy) return status | SR_WIP;
        if (busy_reads) { busy_reads--; return status | SR_WIP; }
        return status;
    case SPINOR_OP_RDCR: return 0;
    case SPINOR_OP_WREN:
        assert(control()==0);
        if(!ignore_wren) status |= SR_WEL;
        return 0;
    case SPINOR_OP_WRDI: status &= ~SR_WEL; return 0;
    case SPINOR_OP_BE_4K: case SPINOR_OP_SE: case 0x52: {
        size_t size=opcode()==SPINOR_OP_BE_4K ? SZ_4K : opcode()==SPINOR_OP_SE ? SZ_64K : SZ_32K;
        size_t offset=(const u8 *)p-flash;
        assert(control()==BIT(3) && (status & SR_WEL) && !(offset % size));
        assert(offset+size <= sizeof(flash));
        erases++;
        if(!ignore_erase) memset(flash+offset,0xff,size);
        status &= ~SR_WEL; busy_reads=2;
        if(mutation_timeout) stuck_busy=true;
        return 0;
    }
    default:
        assert(opcode()==SPINOR_OP_READ || opcode()==SPINOR_OP_RDSFDP || opcode()==SPINOR_OP_READ_FAST);
        return *(const u8 *)p;
    }
}
static void writeb(u8 value, void *p)
{
    assert(opcode()==SPINOR_OP_PP && control()==(BIT(4)|BIT(3)) && (status & SR_WEL));
    assert((uintptr_t)p >= (uintptr_t)flash && (uintptr_t)p < (uintptr_t)flash+sizeof(flash));
    programs++; accesses++;
    if(!ignore_program) *(u8 *)p &= value;
    status &= ~SR_WEL; busy_reads=2;
    if(mutation_timeout) stuck_busy=true;
}
#include "sfc-functions.h"
static struct regmap map;
static struct rtd1395_sfc h;
static void reset(void)
{
    memset(&h,0,sizeof(h)); memset(regs,0,sizeof(regs)); memset(flash,0xff,sizeof(flash));
    h.regs=regs; h.window=flash; h.sb2=&map; h.window_size=SZ_16M;
    h.nor.priv=&h; h.nor.mtd.size=SZ_16M; h.nor.addr_nbytes=3;
    h.nor.read_opcode=SPINOR_OP_READ; h.nor.program_opcode=SPINOR_OP_PP; h.nor.erase_opcode=SPINOR_OP_BE_4K;
    h.identified=true;
    jiffies=accesses=programs=erases=busy_reads=status=0; map.fault=0;
    ignore_wren=ignore_program=ignore_erase=stuck_busy=mutation_timeout=sync_fault_after_program=false;
    writel(0x1234,regs+SFC_WP);
}
static void wren(void) { assert(!sfc_write_reg(&h.nor,SPINOR_OP_WREN,NULL,0)); }
int main(void)
{
    u8 b[300], expected[300]; unsigned before;
    reset(); h.identified=false;
    assert(!sfc_read_reg(&h.nor,SPINOR_OP_RDID,b,6));
    assert(b[0]==0xef && b[1]==0x40 && b[2]==0x18 && b[3]==0xff && b[5]==0xff);
    before=accesses;
    assert(sfc_write_reg(&h.nor,SPINOR_OP_WREN,NULL,0)==-EOPNOTSUPP);
    assert(sfc_read_reg(&h.nor,SPINOR_OP_RDID,b,2)==-EINVAL && accesses==before && !programs && !erases);
    for(unsigned i=0;i<300;i++) flash[i]=i;
    h.nor.read_opcode=SPINOR_OP_RDSFDP; h.nor.read_dummy=8;
    assert(sfc_read(&h.nor,1,13,b)==13 && !memcmp(b,flash+1,13));
    assert(opcode()==SPINOR_OP_READ && !programs && !erases);
    reset(); for(unsigned i=0;i<300;i++) flash[i]=i;
    for(unsigned offset=0;offset<4;offset++) for(unsigned len=0;len<20;len++)
        assert(sfc_read(&h.nor,offset,len,b)==len && !memcmp(b,flash+offset,len));
    before=accesses;
    assert(sfc_read(&h.nor,-1,1,b)==-EINVAL);
    assert(sfc_read(&h.nor,SZ_16M,1,b)==-EINVAL);
    assert(sfc_read(&h.nor,SZ_16M-1,SIZE_MAX,b)==-EINVAL && accesses==before);
    h.nor.addr_nbytes=4; assert(sfc_read(&h.nor,0,1,b)==-EOPNOTSUPP);
    reset(); memset(b,0x5a,sizeof(b)); memcpy(expected,b,sizeof(b));
    assert(sfc_write(&h.nor,0,1,b)==-EACCES && !programs);
    wren(); assert(sfc_write(&h.nor,255,256,b)==1 && programs==1 && flash[255]==0x5a && flash[256]==0xff);
    assert(!memcmp(b,expected,sizeof(b)) && readl(regs+SFC_WP)==0x1234);
    wren(); assert(sfc_write(&h.nor,SZ_16M-1,1,b)==1 && flash[SZ_16M-1]==0x5a);
    before=accesses; assert(sfc_write(&h.nor,SZ_16M-1,2,b)==-EINVAL && accesses==before);
    assert(sfc_write_reg(&h.nor,1,b,1)==-EOPNOTSUPP && accesses==before);
    assert(sfc_write_reg(&h.nor,0xb7,NULL,0)==-EOPNOTSUPP && accesses==before);
    assert(!sfc_write_reg(&h.nor,SPINOR_OP_WRDI,NULL,0));
    reset(); ignore_wren=true; assert(sfc_write_reg(&h.nor,SPINOR_OP_WREN,NULL,0)==-EACCES && !programs);
    reset(); wren(); ignore_program=true; assert(sfc_write(&h.nor,0,1,b)==-EIO && !h.failed);
    reset(); memset(flash,0,sizeof(flash)); wren(); assert(!sfc_erase(&h.nor,SZ_16M-SZ_4K));
    assert(erases==1 && flash[SZ_16M-1]==0xff && readl(regs+SFC_WP)==0x1234);
    before=accesses; assert(sfc_erase(&h.nor,1)==-EINVAL && accesses==before);
    assert(sfc_erase(&h.nor,SZ_16M)==-EINVAL && accesses==before);
    assert(sfc_erase(&h.nor,-(loff_t)SZ_4K)==-EINVAL && accesses==before);
    h.nor.erase_opcode=0xc7; assert(sfc_erase(&h.nor,0)==-EOPNOTSUPP && accesses==before);
    reset(); h.nor.erase_opcode=SPINOR_OP_SE; memset(flash,0,SZ_64K); wren(); assert(!sfc_erase(&h.nor,0) && flash[SZ_64K-1]==0xff);
    reset(); h.nor.erase_opcode=0x52; memset(flash,0,SZ_32K); wren(); assert(!sfc_erase(&h.nor,0) && flash[SZ_32K-1]==0xff);
    reset(); ignore_erase=true; flash[100]=0; wren(); assert(sfc_erase(&h.nor,0)==-EIO && !h.failed);
    reset(); wren(); mutation_timeout=true; assert(sfc_write(&h.nor,0,1,b)==-ETIMEDOUT && h.failed);
    assert(readl(regs+SFC_WP)==0x1234); before=accesses;
    assert(sfc_read(&h.nor,0,1,b)==-EIO && sfc_erase(&h.nor,0)==-EIO && accesses==before);
    reset(); wren(); mutation_timeout=true; assert(sfc_erase(&h.nor,0)==-ETIMEDOUT && h.failed);
    reset(); map.fault=-EIO; assert(sfc_read(&h.nor,0,1,b)==-EIO && h.failed);
    reset(); wren(); sync_fault_after_program=true; assert(sfc_write(&h.nor,0,1,b)==-EIO && h.failed && readl(regs+SFC_WP)==0x1234);
    reset(); stuck_busy=true; assert(sfc_prepare(&h.nor)==-ETIMEDOUT && h.failed && !h.lock.locked);
    reset(); assert(!sfc_prepare(&h.nor) && h.lock.locked); sfc_unprepare(&h.nor); assert(!h.lock.locked && opcode()==SPINOR_OP_READ);
    reset(); jiffies=~0UL-500; stuck_busy=true; assert(sfc_wait_ready(&h,SFC_READY_MS)==-ETIMEDOUT && h.failed);
    puts("SFC: actual PIO identity, read/SFDP, bounds, program/erase, protection, polling and failure checks passed");
    return 0;
}
