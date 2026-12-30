`timescale 1 ps/1 ps

// ---------------------------------------------------------------------------------------------
// Memory model (one per CPU instance). Reads: drives data = m[address] (weak strength, so a CPU
// driving the bus overrides it) while readM is 1. Writes (only when wr_en): at a posedge with
// inputReady = 1 (CPU out of reset), a value driven by the CPU on the bus is stored at address.
// ---------------------------------------------------------------------------------------------
module tb_memory (
    input         clk,
    input         readM,
    input  [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         wr_en
);
    logic [15:0] m [0:65535];
    assign (weak0, weak1) data = (readM === 1'b1) ? m[address] : 16'bz;
    always @(posedge clk) begin
        if (wr_en && inputReady === 1'b1) begin
            if (readM === 1'b1) begin
                if (data !== m[address]) m[address] <= data;
            end else if (readM === 1'b0) begin
                if (data !== 16'bz) m[address] <= data;
            end
        end
    end
endmodule

// ---------------------------------------------------------------------------------------------
// Stimulus: reset, inputReady, program/data memories and a random program generator.
// The generator is an instruction-set model that emits each instruction lazily at the address
// where execution currently is, so it always knows the register values. Control transfers only
// go to fresh (never written) addresses, so no code is ever executed twice.
//  * cycle-accurate segments: only non-memory instructions; every output compared every sample
//  * memory segments (LWD/SWD; their timing is not specified): outputs are masked while running,
//    then (both CPUs halted) compared again; additionally the sequence of WWD values and the
//    final data memory contents of both CPUs must agree.
// ---------------------------------------------------------------------------------------------
module stimulus_gen (
    input               clk,
    output logic        reset_n,
    output logic        inputReady,
    input               readM_ref,
    input        [15:0] address_ref,
    inout        [15:0] data_ref,
    input               readM_dut,
    input        [15:0] address_dut,
    inout        [15:0] data_dut,
    output logic        cmp_en,     // 1: compare all outputs at this sample
    output logic        trace_chk,  // 1: compare WWD sequences and data memories
    output logic        mem_ok      // data memories of both CPUs agree (valid with trace_chk)
);
    localparam int CODE_SZ = 4096;          // code lives in 0x0000-0x0FFF
    localparam int DBASE   = 32768;         // data region 0x8000-0x80FF
    localparam int DSZ     = 256;
    localparam logic [15:0] FILL = 16'hF01D; // HLT

    logic wr_en = 1'b0;
    int   ir_pct = 0;                       // inputReady probability (percent)

    tb_memory mem_r (.clk, .readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady, .wr_en(wr_en && reset_n));
    tb_memory mem_d (.clk, .readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady, .wr_en(wr_en && reset_n));

    always @(posedge clk) inputReady <= (ir_pct >= 100) ? 1'b1 : (($urandom % 100) < ir_pct);

    // ------------------------------------------------------------------ program generator
    logic [15:0] prog  [0:CODE_SZ-1];
    bit          used  [0:CODE_SZ-1];
    logic [15:0] dmem0 [0:DSZ-1];
    logic [15:0] dm    [0:DSZ-1];
    logic [15:0] R [0:3];
    bit          V [0:3];      // register value identical in every legal design
    int pc, ninst, ncyc, nmem, last_st, pend_wwd;
    bit mem_ops;

    function automatic logic [15:0] enc_r(input int rs_, input int rt_, input int rd_, input int f);
        return {4'hF, rs_[1:0], rt_[1:0], rd_[1:0], f[5:0]};
    endfunction
    function automatic logic [15:0] enc_i(input int op, input int rs_, input int rt_, input int imm);
        return {op[3:0], rs_[1:0], rt_[1:0], imm[7:0]};
    endfunction
    function automatic logic [15:0] enc_j(input int op, input int t);
        return {op[3:0], t[11:0]};
    endfunction
    function automatic logic [15:0] sx(input int imm);
        return {{8{imm[7]}}, imm[7:0]};
    endfunction

    function automatic bit fresh(input int a);
        if (a < 1 || a > CODE_SZ - 4) return 0;
        return !used[a] && !used[a+1] && !used[a+2];
    endfunction

    function automatic int pick_target(input bit no28, input bit lo7);
        int t;
        t = 16 + $urandom % (CODE_SZ - 32);
        while (!fresh(t) || (no28 && t[5:0] == 6'd28) || (lo7 && t[7])) t = 16 + $urandom % (CODE_SZ - 32);
        return t;
    endfunction

    function automatic int pick_valid();
        int s, k, r;
        s = $urandom % 4; r = -1;
        for (int i = 0; i < 4; i++) begin
            k = (s + i) % 4;
            if (r < 0 && V[k]) r = k;
        end
        return r;
    endfunction

    // immediates of register-writing I-type instructions avoid imm[5:0] == 28, because the
    // provided Control decodes func == WWD without checking the opcode (RegWrite = 0 then)
    function automatic int rnd_imm();
        int v;
        case ($urandom % 6)
            0: v = $urandom % 8;
            1: v = 255 - $urandom % 8;
            2: v = ($urandom % 2) ? 8'h7F : 8'h80;
            default: v = $urandom % 256;
        endcase
        if (v[5:0] == 6'd28) v = v ^ 1;
        return v;
    endfunction

    function automatic void emit(input logic [15:0] w);
        prog[pc] = w; used[pc] = 1'b1;
    endfunction
    function automatic void step(input int npc, input int cyc);
        ninst++; ncyc += cyc; pc = npc;
    endfunction

    function automatic bit try_alu_r();
        int f, a, b, d;
        logic [15:0] res;
        f = $urandom % 8;
        a = pick_valid(); if (a < 0) return 0;
        if (f < 4) begin
            b = ($urandom % 3 == 0) ? a : pick_valid();
        end else b = $urandom % 4;
        d = $urandom % 4;
        case (f)
            0: res = R[a] + R[b];
            1: res = R[a] - R[b];
            2: res = R[a] & R[b];
            3: res = R[a] | R[b];
            4: res = ~R[a];
            5: res = ~R[a] + 16'd1;
            6: res = R[a] << 1;
            default: res = {R[a][15], R[a][15:1]};
        endcase
        emit(enc_r(a, b, d, f));
        R[d] = res; V[d] = 1;
        step(pc + 1, 2);
        return 1;
    endfunction

    function automatic bit try_imm();
        int k, a, t, imm;
        logic [15:0] res;
        k = $urandom % 3;               // ADI, ORI, LHI
        imm = rnd_imm();
        t = $urandom % 4;
        if (k == 2) a = $urandom % 4;
        else begin a = pick_valid(); if (a < 0) return 0; end
        case (k)
            0: res = R[a] + sx(imm);
            1: res = R[a] | sx(imm);
            default: res = {imm[7:0], 8'h00};
        endcase
        emit(enc_i(4 + k, a, t, imm));
        R[t] = res; V[t] = 1;
        step(pc + 1, 2);
        return 1;
    endfunction

    function automatic bit try_wwd();
        int a;
        a = pick_valid(); if (a < 0) return 0;
        emit(enc_r(a, $urandom % 4, $urandom % 4, 28));
        step(pc + 1, 2);
        return 1;
    endfunction

    function automatic bit try_branch();
        int k, a, b, imm, tgt, tries;
        bit taken;
        k = $urandom % 4;               // BNE, BEQ, BGZ, BLZ
        a = pick_valid(); if (a < 0) return 0;
        if (k < 2) begin
            b = ($urandom % 3 == 0) ? a : pick_valid();
            taken = (k == 0) ? (R[a] != R[b]) : (R[a] == R[b]);
        end else begin
            // BGZ/BLZ only on non-negative values: for negative ones the provided ALU's bcond
            // (unsigned compare) and the instruction-set text disagree
            if (R[a][15]) return 0;
            b = $urandom % 4;
            taken = (k == 2) ? (R[a] != 16'd0) : 1'b0;
        end
        if (taken) begin
            tries = 0;
            imm = 1; tgt = pc + 1;
            while (tries < 20) begin
                imm = ($urandom % 8 == 0) ? (255 - $urandom % 8) : (1 + $urandom % 8);
                tgt = pc + ((imm >= 128) ? imm - 256 : imm);
                if (tgt == pc + 1 || fresh(tgt)) tries = 100;
                else tries++;
            end
            if (tries != 100) return 0;
        end else begin
            imm = $urandom % 256;
            tgt = pc + 1;
        end
        emit(enc_i(k, a, b, imm));
        step(tgt, 2);
        return 1;
    endfunction

    function automatic bit try_jmp_jal();
        int t, jal;
        jal = $urandom % 2;
        t = pick_target(jal, 0);
        emit(enc_j(jal ? 10 : 9, t));
        if (jal) begin R[3] = pc + 1; V[3] = 1; end
        step(t, 2);
        return 1;
    endfunction

    function automatic bit try_jpr_jrl();
        int s, k, a, jrl, d, tgt;
        s = $urandom % 4; a = -1;
        for (int i = 0; i < 4; i++) begin
            k = (s + i) % 4;
            if (a < 0 && V[k] && fresh(R[k])) a = k;
        end
        if (a < 0) return 0;
        jrl = $urandom % 2; d = $urandom % 4; tgt = R[a];
        emit(enc_r(a, $urandom % 4, d, jrl ? 26 : 25));
        // JPR must not write a register; a design using Control's RegWrite would write rd anyway,
        // so rd becomes "unknown" (never read again before it is rewritten)
        if (jrl) begin R[d] = pc + 1; V[d] = 1; end
        else V[d] = 0;
        step(tgt, 2);
        return 1;
    endfunction

    function automatic bit try_setup_target();   // LHI k, hi ; ORI k, k, lo  -> k = fresh address
        int t, k;
        t = pick_target(1, 1);
        k = $urandom % 4;
        emit(enc_i(6, $urandom % 4, k, t >> 8)); R[k] = {t[15:8], 8'h00}; V[k] = 1; step(pc + 1, 2);
        emit(enc_i(5, k, k, t & 255));          R[k] = t[15:0];           step(pc + 1, 2);
        return 1;
    endfunction

    function automatic bit try_eni_dsi();
        int d;
        d = $urandom % 4;
        emit(enc_r($urandom % 4, $urandom % 4, d, ($urandom % 2) ? 30 : 31));
        V[d] = 0;   // same reason as JPR
        step(pc + 1, 2);
        return 1;
    endfunction

    // base register k usable for a data access: offsets g_lo..g_hi keep the address in the region
    int g_lo, g_hi;
    function automatic bit base_ok(input int k);
        int b;
        b = R[k];
        g_lo = DBASE - b;           if (g_lo < -128) g_lo = -128;
        g_hi = DBASE + DSZ - 1 - b; if (g_hi > 127)  g_hi = 127;
        return V[k] && (g_lo <= g_hi);
    endfunction

    function automatic int pick_base();   // sets g_lo / g_hi for the returned register
        int s, k, r;
        s = $urandom % 4; r = -1;
        for (int i = 0; i < 4; i++) begin
            k = (s + i) % 4;
            if (r < 0 && base_ok(k)) r = k;
        end
        if (r >= 0) void'(base_ok(r));
        return r;
    endfunction

    function automatic bit try_setup_dbase();   // LHI k, 0x80 [; ADI k, k, off]
        int k, imm;
        k = $urandom % 4;
        emit(enc_i(6, $urandom % 4, k, 8'h80)); R[k] = 16'h8000; V[k] = 1; step(pc + 1, 2);
        if ($urandom % 2) begin
            imm = $urandom % 128; if (imm[5:0] == 6'd28) imm = 27;
            emit(enc_i(4, k, k, imm)); R[k] = R[k] + imm; step(pc + 1, 2);
        end
        return 1;
    endfunction

    function automatic int pick_off(input int k, input int lo, input int hi, input bit no28);
        int off, tries;
        tries = 0;
        off = lo + $urandom % (hi - lo + 1);
        if (last_st >= 0 && ($urandom % 2) && (last_st - R[k] >= lo) && (last_st - R[k] <= hi)) off = last_st - R[k];
        while (no28 && off[5:0] == 6'd28 && tries < 20) begin off = lo + $urandom % (hi - lo + 1); tries++; end
        if (no28 && off[5:0] == 6'd28) off = -1000;
        return off;
    endfunction

    function automatic bit try_swd();
        int k, lo, hi, off, t, addr;
        k = pick_base(); if (k < 0) return 0;
        lo = g_lo; hi = g_hi;
        t = pick_valid(); if (t < 0) return 0;
        off = pick_off(k, lo, hi, 0);
        addr = R[k] + off;
        emit(enc_i(8, k, t, off & 255));
        dm[addr - DBASE] = R[t]; last_st = addr; nmem++;
        step(pc + 1, 3);
        return 1;
    endfunction

    function automatic bit try_lwd();
        int k, lo, hi, off, t, addr;
        k = pick_base(); if (k < 0) return 0;
        lo = g_lo; hi = g_hi;
        off = pick_off(k, lo, hi, 1); if (off == -1000) return 0;
        t = $urandom % 4;
        addr = R[k] + off;
        emit(enc_i(7, k, t, off & 255));
        R[t] = dm[addr - DBASE]; V[t] = 1; nmem++;
        if ($urandom % 10 < 7) pend_wwd = t;
        step(pc + 1, 4);
        return 1;
    endfunction

    function automatic void gen_one();
        bit ok;
        int c, t;
        if (!fresh(pc + 1)) begin               // sequential space exhausted: jump away
            t = pick_target(0, 0);
            emit(enc_j(9, t)); step(t, 2);
            return;
        end
        if (pend_wwd >= 0) begin
            t = pend_wwd; pend_wwd = -1;
            if (V[t]) begin emit(enc_r(t, $urandom % 4, $urandom % 4, 28)); step(pc + 1, 2); return; end
        end
        ok = 0;
        while (!ok) begin
            c = $urandom % 100;
            if      (c < 22) ok = try_alu_r();
            else if (c < 36) ok = try_imm();
            else if (c < 46) ok = try_wwd();
            else if (c < 58) ok = try_branch();
            else if (c < 63) ok = try_jmp_jal();
            else if (c < 70) ok = try_jpr_jrl();
            else if (c < 76) ok = try_setup_target();
            else if (c < 79) ok = try_eni_dsi();
            else if (!mem_ops) begin
                if (c < 90) ok = try_alu_r(); else ok = try_wwd();
            end
            else if (c < 85) ok = try_setup_dbase();
            else if (c < 92) ok = try_swd();
            else             ok = try_lwd();
        end
    endfunction

    task automatic clear_prog();
        for (int a = 0; a < CODE_SZ; a++) begin prog[a] = FILL; used[a] = 0; end
        for (int i = 0; i < DSZ; i++) begin dmem0[i] = $urandom; dm[i] = dmem0[i]; end
    endtask

    task automatic gen_program(input int n, input bit with_mem);
        clear_prog();
        mem_ops = with_mem;
        for (int k = 0; k < 4; k++) begin R[k] = 16'd0; V[k] = 1; end
        pc = 0; ninst = 0; ncyc = 0; nmem = 0; last_st = -1; pend_wwd = -1;
        while (ninst < n) gen_one();
        if (!with_mem && ($urandom % 4 == 0)) prog[pc] = enc_j(9, pc);                // endless self loop
        else prog[pc] = enc_r($urandom % 4, $urandom % 4, $urandom % 4, 29);           // HLT
        used[pc] = 1;
        ncyc += 2;
    endtask

    task automatic load_program();
        for (int a = 0; a < CODE_SZ; a++) begin mem_r.m[a] = prog[a]; mem_d.m[a] = prog[a]; end
        for (int i = 0; i < DSZ; i++) begin mem_r.m[DBASE + i] = dmem0[i]; mem_d.m[DBASE + i] = dmem0[i]; end
    endtask

    // directed program: every non-memory instruction, branches taken / not taken, JAL + JPR return,
    // JRL, ENI/DSI, a backward taken branch, ends with HLT
    task automatic directed_alu_program();
        clear_prog();
        prog['h000] = enc_i(6, 0, 0, 'h12);    // LHI r0, 0x12        r0 = 1200
        prog['h001] = enc_i(5, 0, 0, 'h34);    // ORI r0, r0, 0x34    r0 = 1234
        prog['h002] = enc_r(0, 0, 0, 28);      // WWD r0
        prog['h003] = enc_i(4, 0, 1, 'hFF);    // ADI r1, r0, -1      r1 = 1233
        prog['h004] = enc_r(0, 1, 2, 0);       // ADD r2 = r0 + r1    2467
        prog['h005] = enc_r(1, 0, 3, 1);       // SUB r3 = r1 - r0    FFFF
        prog['h006] = enc_r(2, 0, 0, 28);      // WWD r2
        prog['h007] = enc_r(3, 0, 0, 28);      // WWD r3
        prog['h008] = enc_r(0, 3, 2, 2);       // AND r2 = r0 & r3    1234
        prog['h009] = enc_r(0, 1, 1, 3);       // ORR r1 = r0 | r1    1237
        prog['h00A] = enc_r(0, 0, 3, 4);       // NOT r3 = ~r0        EDCB
        prog['h00B] = enc_r(1, 0, 0, 28);      // WWD r1
        prog['h00C] = enc_r(3, 0, 0, 28);      // WWD r3
        prog['h00D] = enc_r(0, 0, 2, 5);       // TCP r2 = -r0        EDCC
        prog['h00E] = enc_r(0, 0, 1, 6);       // SHL r1 = r0 << 1    2468
        prog['h00F] = enc_r(2, 0, 3, 7);       // SHR r3 = r2 >>> 1   F6E6
        prog['h010] = enc_r(2, 0, 0, 28);      // WWD r2
        prog['h011] = enc_r(1, 0, 0, 28);      // WWD r1
        prog['h012] = enc_r(3, 0, 0, 28);      // WWD r3
        prog['h013] = enc_i(1, 0, 0, 2);       // BEQ r0, r0, +2      taken -> 015
        prog['h014] = enc_r(3, 0, 0, 28);      //   (skipped)
        prog['h015] = enc_i(0, 0, 0, 5);       // BNE r0, r0, +5      not taken
        prog['h016] = enc_i(0, 0, 1, 2);       // BNE r0, r1, +2      taken -> 018
        prog['h017] = enc_r(0, 0, 0, 28);      //   (skipped)
        prog['h018] = enc_i(2, 0, 0, 2);       // BGZ r0, +2          taken -> 01A
        prog['h019] = enc_r(0, 0, 0, 28);      //   (skipped)
        prog['h01A] = enc_i(3, 0, 0, 2);       // BLZ r0, +2          not taken
        prog['h01B] = enc_i(1, 0, 1, 2);       // BEQ r0, r1, +2      not taken
        prog['h01C] = enc_i(6, 0, 2, 0);       // LHI r2, 0           r2 = 0
        prog['h01D] = enc_i(2, 2, 0, 3);       // BGZ r2, +3          not taken
        prog['h01E] = enc_j(10, 'h040);        // JAL 040             r3 = 01F
        prog['h040] = enc_r(3, 0, 0, 28);      // WWD r3
        prog['h041] = enc_r(3, 0, 2, 25);      // JPR r3              -> 01F (r2 now unknown)
        prog['h01F] = enc_i(6, 0, 1, 0);       // LHI r1, 0
        prog['h020] = enc_i(5, 1, 1, 'h60);    // ORI r1, r1, 0x60    r1 = 0060
        prog['h021] = enc_r(1, 0, 2, 26);      // JRL r2, r1          r2 = 0022, -> 060
        prog['h060] = enc_r(2, 0, 0, 28);      // WWD r2
        prog['h061] = enc_r(0, 0, 0, 30);      // ENI                 (r0 now unknown)
        prog['h062] = enc_r(1, 1, 0, 31);      // DSI
        prog['h063] = enc_i(4, 1, 0, 'h7F);    // ADI r0, r1, 0x7F    r0 = 00DF
        prog['h064] = enc_r(0, 0, 0, 28);      // WWD r0
        prog['h065] = enc_i(1, 1, 1, 'hFA);    // BEQ r1, r1, -6      taken -> 05F
        prog['h05F] = enc_j(9, 'h070);         // JMP 070
        prog['h070] = enc_i(4, 1, 1, 'hFF);    // ADI r1, r1, -1      r1 = 005F
        prog['h071] = enc_r(1, 0, 0, 28);      // WWD r1
        prog['h072] = enc_r(0, 0, 0, 29);      // HLT
    endtask

    // directed memory program: store, load back, load initial data, negative offset
    task automatic directed_mem_program();
        clear_prog();
        prog[0]  = enc_i(6, 0, 1, 'h80);       // LHI r1, 0x80        r1 = 8000
        prog[1]  = enc_i(6, 0, 2, 'h5A);       // LHI r2, 0x5A
        prog[2]  = enc_i(5, 2, 2, 'h3C);       // ORI r2, r2, 0x3C    r2 = 5A3C
        prog[3]  = enc_i(8, 1, 2, 5);          // SWD r2 -> [r1+5]
        prog[4]  = enc_i(7, 1, 3, 5);          // LWD r3 <- [r1+5]
        prog[5]  = enc_r(3, 0, 0, 28);         // WWD r3
        prog[6]  = enc_i(7, 1, 0, 'h10);       // LWD r0 <- [r1+0x10]
        prog[7]  = enc_r(0, 0, 0, 28);         // WWD r0
        prog[8]  = enc_i(8, 1, 0, 'h7F);       // SWD r0 -> [r1+0x7F]
        prog[9]  = enc_i(4, 1, 1, 'h40);       // ADI r1, r1, 0x40    r1 = 8040
        prog[10] = enc_i(7, 1, 2, 'h3F);       // LWD r2 <- [r1+0x3F] (= r0)
        prog[11] = enc_r(2, 0, 0, 28);         // WWD r2
        prog[12] = enc_i(7, 1, 1, 'hC0);       // LWD r1 <- [r1-0x40]
        prog[13] = enc_r(1, 0, 0, 28);         // WWD r1
        prog[14] = enc_i(6, 0, 3, 'h80);       // LHI r3, 0x80        r3 = 8000
        prog[15] = enc_i(8, 3, 1, 'h20);       // SWD r1 -> [8020]
        prog[16] = enc_r(0, 0, 0, 29);         // HLT
        ncyc = 80; nmem = 7;
    endtask

    // ------------------------------------------------------------------ segment control
    task automatic reset_assert();          // asynchronous, in the middle of a cycle
        @(posedge clk); #2 reset_n = 1'b0;
    endtask
    task automatic reset_release(input int n);
        repeat (n) @(posedge clk);
        if ($urandom % 2) reset_n <= 1'b1;              // at a posedge
        else begin @(negedge clk); #2 reset_n = 1'b1; end // in the middle of a cycle
    endtask

    // called while reset is asserted; ends with reset asserted again
    task automatic seg_cycle(input int ir, input int dur);
        load_program();
        wr_en = 1'b0; cmp_en = 1'b1; ir_pct = ir;
        reset_release(1 + $urandom % 3);
        repeat (dur) @(posedge clk);
        reset_assert();
    endtask

    task automatic seg_mem();
        load_program();
        wr_en = 1'b1; cmp_en = 1'b0; ir_pct = 100;
        reset_release(1 + $urandom % 2);
        repeat (ncyc + 3 * nmem + 20) @(posedge clk);
        #2 cmp_en = 1'b1;                              // both CPUs halted by now
        repeat (8) @(posedge clk);
        mem_ok = 1'b1;
        for (int i = 0; i < DSZ; i++) if (mem_r.m[DBASE + i] !== mem_d.m[DBASE + i]) mem_ok = 1'b0;
        #2 trace_chk = 1'b1;
        @(posedge clk); #2 trace_chk = 1'b0;
        reset_assert();
        wr_en = 1'b0;
    endtask

    initial begin
        reset_n <= 1'b0; inputReady <= 1'b0; cmp_en <= 1'b1; trace_chk <= 1'b0; mem_ok <= 1'b1;
        for (int a = 0; a < 65536; a++) begin mem_r.m[a] = FILL; mem_d.m[a] = FILL; end

        // 1) directed program; first fetch has to wait for inputReady (readM=1, address=0)
        directed_alu_program(); load_program();
        repeat (2) @(posedge clk);
        reset_n <= 1'b1;
        repeat (5) @(posedge clk);
        #2 ir_pct = 100;
        repeat (130) @(posedge clk);
        reset_assert();
        // 2) same program with random inputReady, then with sparse inputReady
        directed_alu_program(); seg_cycle(50, 400);
        directed_alu_program(); seg_cycle(15, 800);
        // 3) directed memory program (timing of LWD/SWD not checked)
        directed_mem_program(); seg_mem();

        // 4) random programs
        repeat (40) begin
            case ($urandom % 5)
                0: begin gen_program(60 + $urandom % 100, 0); seg_cycle(100, 50 + $urandom % 400); end
                1: begin gen_program(60 + $urandom % 100, 0); seg_cycle(60,  100 + $urandom % 500); end
                2: begin gen_program(40 + $urandom % 60, 0);  seg_cycle(25,  100 + $urandom % 500); end
                default: begin gen_program(20 + $urandom % 50, 1); seg_mem(); end
            endcase
        end
        repeat (3) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_readM;
        int errortime_readM;
        int errors_address;
        int errortime_address;
        int errors_data;
        int errortime_data;
        int errors_num_inst;
        int errortime_num_inst;
        int errors_output_port;
        int errortime_output_port;
        int errors_trace;
        int errortime_trace;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        reset_n, inputReady;
    logic        cmp_en, trace_chk, mem_ok;
    wire         readM_ref, readM_dut;
    wire  [15:0] address_ref, address_dut;
    wire  [15:0] data_ref, data_dut;
    wire  [15:0] num_inst_ref, num_inst_dut;
    wire  [15:0] output_port_ref, output_port_dut;

    stimulus_gen stim1 (
        .clk, .reset_n, .inputReady,
        .readM_ref, .address_ref, .data_ref,
        .readM_dut, .address_dut, .data_dut,
        .cmp_en, .trace_chk, .mem_ok );

    RefModule good1 (
        .readM(readM_ref),
        .address(address_ref),
        .data(data_ref),
        .inputReady,
        .reset_n,
        .clk,
        .num_inst(num_inst_ref),
        .output_port(output_port_ref) );

    TopModule top_module1 (
        .readM(readM_dut),
        .address(address_dut),
        .data(data_dut),
        .inputReady,
        .reset_n,
        .clk,
        .num_inst(num_inst_dut),
        .output_port(output_port_dut) );

    // exact 4-state comparison (z must match z, e.g. output_port); reference X = don't care;
    // zdc: reference Z = don't care too (used for the data bus: only the values that are really
    // on the bus - memory read data, store data - are checked)
    function automatic bit tb_ok(input logic [15:0] r, input logic [15:0] d, input bit zdc);
        for (int i = 0; i < 16; i++)
            if (r[i] !== 1'bx && !(zdc && r[i] === 1'bz) && r[i] !== d[i]) return 0;
        return 1;
    endfunction

    // WWD value sequences (checked at the end of memory segments)
    logic [31:0] oh_ref, oh_dut;
    int          oc_ref, oc_dut;

    bit bad;
    always begin
        #4;
        if (reset_n === 1'b0) begin
            oh_ref = 0; oh_dut = 0; oc_ref = 0; oc_dut = 0;
        end else if (clk == 1'b0) begin           // once per cycle (just before posedge)
            if (output_port_ref !== 16'hzzzz) begin oh_ref = (oh_ref * 32'd16777619) ^ output_port_ref; oc_ref++; end
            if (output_port_dut !== 16'hzzzz) begin oh_dut = (oh_dut * 32'd16777619) ^ output_port_dut; oc_dut++; end
        end
        if (cmp_en || trace_chk) begin
            stats1.clocks++;
            bad = 0;
            if (cmp_en) begin
                if (!tb_ok({15'd0, readM_ref}, {15'd0, readM_dut}, 0)) begin
                    if (stats1.errors_readM == 0) stats1.errortime_readM = $time;
                    stats1.errors_readM++; bad = 1;
                end
                if (!tb_ok(address_ref, address_dut, 0)) begin
                    if (stats1.errors_address == 0) stats1.errortime_address = $time;
                    stats1.errors_address++; bad = 1;
                end
                if (!tb_ok(data_ref, data_dut, 1)) begin
                    if (stats1.errors_data == 0) stats1.errortime_data = $time;
                    stats1.errors_data++; bad = 1;
                end
                if (!tb_ok(num_inst_ref, num_inst_dut, 0)) begin
                    if (stats1.errors_num_inst == 0) stats1.errortime_num_inst = $time;
                    stats1.errors_num_inst++; bad = 1;
                end
                if (!tb_ok(output_port_ref, output_port_dut, 0)) begin
                    if (stats1.errors_output_port == 0) stats1.errortime_output_port = $time;
                    stats1.errors_output_port++; bad = 1;
                end
            end
            if (trace_chk) begin
                if (mem_ok !== 1'b1 || oh_ref !== oh_dut || oc_ref != oc_dut) begin
                    if (stats1.errors_trace == 0) stats1.errortime_trace = $time;
                    stats1.errors_trace++; bad = 1;
                end
            end
            if (bad) begin
                if (stats1.errors == 0) stats1.errortime = $time;
                stats1.errors++;
            end
        end
        #1;
    end

    final begin
        if (stats1.errors_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", stats1.errors_readM, stats1.errortime_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (stats1.errors_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", stats1.errors_address, stats1.errortime_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (stats1.errors_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", stats1.errors_data, stats1.errortime_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");
        if (stats1.errors_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", stats1.errors_num_inst, stats1.errortime_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (stats1.errors_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", stats1.errors_output_port, stats1.errortime_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        if (stats1.errors_trace) $display("Hint: LWD/SWD program results (WWD values / data memory) differ in %0d checks. First at time %0d.", stats1.errors_trace, stats1.errortime_trace);
        else $display("Hint: LWD/SWD program results have no mismatches.");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
