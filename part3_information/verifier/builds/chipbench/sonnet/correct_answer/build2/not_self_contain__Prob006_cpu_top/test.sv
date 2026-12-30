`timescale 1ns/1ps
// Testbench for the simplified 16-bit CPU (TopModule with inout data bus).
//
// Two complete systems are simulated side by side: RefModule + Tb_Mem and TopModule + an identical Tb_Mem, each with
// its own bus wire. Tb_Mem is a read-only memory image (instructions and data come from one function of the address)
// with configurable response latency; it answers a request (readM=1, or a bus write = bus driven while readM=0)
// with inputReady=1 + valid data after `latency` cycles, drives a decoy value on the bus while the request waits,
// and logs every completed transaction (address, data, read/write).
//
// Two kinds of checking:
//  * lock-step (all outputs compared at +2 and +7 of every cycle, 4-state incl. z, bus included):
//      - always for runs without LWD/SWD (the prompt pins the cycle behaviour of instructions without memory access),
//      - for runs with LWD/SWD only while reset is low and in the first cycles after it is released.
//  * event level (for runs with LWD/SWD the cycle timing of the memory phase is not pinned by the prompt):
//      the ordered streams of completed bus transactions, of output_port values and of num_inst values must match
//      the reference, and the DUT must make progress (not be more than ~3x slower than the reference).
// Not exercised (left open by the prompt): RWD/HLT/ENI/DSI, unused R functions, opcodes 11..14, BGZ/BLZ with a negative
// rs (the provided ALU compares an unsigned C), immediates whose low 6 bits equal 28 on register-writing instructions
// (the provided Control module treats func==WWD as "no register write").
//
// Per cycle (relative to posedge clk): +1.0..+1.5 memory model update, +2 sample A, +3 stimulus, +7 sample B,
// +9 pre-edge event sampling.

module Tb_Mem (
    input         clk,
    input         rstn,
    input         readM,
    input  [15:0] address,
    inout  [15:0] data,
    output reg    inputReady,
    input  [15:0] rdword,
    input  [2:0]  lat_mode
);
    reg        drv_en;
    reg [15:0] drv_val;
    assign data = drv_en ? drv_val : 16'bz;

    integer    kprev, kn, cnt, lat, tidx;
    reg [15:0] aprev;

    reg        ev_k [0:4095];
    reg [15:0] ev_a [0:4095];
    reg [15:0] ev_d [0:4095];
    integer    ev_n;

    function automatic [31:0] h32(input [31:0] x);
        reg [31:0] h;
        begin
            h = x ^ (x >> 16); h = h * 32'h7FEB352D; h = h ^ (h >> 15); h = h * 32'h846CA68B; h = h ^ (h >> 16);
            h32 = h;
        end
    endfunction

    function automatic integer lat_of(input integer kind, input [15:0] a, input integer t, input [2:0] m);
        reg [31:0] h;
        integer l;
        begin
            h = h32({a, 16'h0000} ^ t ^ 32'h5BD1E995);
            case (m)
                3'd0: l = 0;
                3'd1: l = 1;
                3'd2: l = 2;
                3'd3: l = h[1:0];
                3'd4: l = h[2:0] % 7;
                default: l = 0;
            endcase
            if (kind == 2 && l == 0) l = 1;      // writes always take at least one extra cycle
            lat_of = l;
        end
    endfunction

    initial begin
        drv_en = 1'b0; drv_val = 16'h0000; inputReady = 1'b0;
        kprev = 0; kn = 0; cnt = 0; lat = 0; tidx = 0; aprev = 16'h0000; ev_n = 0;
    end

    always @(negedge rstn) begin
        drv_en = 1'b0; inputReady = 1'b0; kprev = 0; cnt = 0; tidx = 0;
    end

    always @(posedge clk) begin
        #1.0;
        if (rstn !== 1'b1) begin
            drv_en = 1'b0; inputReady = 1'b0; kprev = 0; cnt = 0; tidx = 0;
        end else begin
            // a request that was answered (inputReady=1) at the edge that just happened is complete
            if (inputReady === 1'b1 && kprev != 0) begin
                tidx = tidx + 1; kprev = 0; cnt = 0;
            end
            drv_en = 1'b0;
            #0.5;
            if (readM === 1'b1)          kn = 1;
            else if (data !== 16'bz)     kn = 2;
            else                         kn = 0;
            if (kn == 0) begin
                kprev = 0; cnt = 0; inputReady = 1'b0;
            end else begin
                if (kprev == kn && aprev == address) cnt = cnt + 1;
                else begin
                    cnt = 0;
                    lat = lat_of(kn, address, tidx, lat_mode);
                end
                kprev = kn; aprev = address;
                inputReady = (cnt >= lat);
                if (kn == 1) begin
                    drv_en  = 1'b1;
                    drv_val = inputReady ? rdword : (~rdword ^ {12'h000, cnt[3:0]});
                end
            end
        end
    end

    // log completed transactions just before the clock edge at which they complete
    always @(negedge clk) begin
        #4;
        if (rstn === 1'b1 && inputReady === 1'b1 && kprev != 0) begin
            if (ev_n < 4096) begin
                ev_k[ev_n] = (kprev == 2);
                ev_a[ev_n] = address;
                ev_d[ev_n] = data;
            end
            ev_n = ev_n + 1;
        end
    end
endmodule

module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    // ------------------------------------------------------------------ configuration
    reg        reset_n;
    reg [2:0]  img_mode;      // 0 random (no mem ops), 1 random (with LWD/SWD), 2 directed D1, 3 directed D2, 4 directed D3
    reg [31:0] img_seed;
    reg [2:0]  lat_mode;
    reg        lock_all;

    // ------------------------------------------------------------------ the two systems
    wire        readM_r, readM_d;
    wire [15:0] addr_r, addr_d, num_r, num_d, outp_r, outp_d;
    wire [15:0] bus_r, bus_d;
    wire        rdy_r, rdy_d;
    wire [15:0] img_r, img_d;

    assign img_r = image(addr_r, img_mode, img_seed);
    assign img_d = image(addr_d, img_mode, img_seed);

    RefModule ref_i (.readM(readM_r), .address(addr_r), .data(bus_r), .inputReady(rdy_r),
                     .reset_n(reset_n), .clk(clk), .num_inst(num_r), .output_port(outp_r));
    TopModule dut_i (.readM(readM_d), .address(addr_d), .data(bus_d), .inputReady(rdy_d),
                     .reset_n(reset_n), .clk(clk), .num_inst(num_d), .output_port(outp_d));
    Tb_Mem mem_r (.clk(clk), .rstn(reset_n), .readM(readM_r), .address(addr_r), .data(bus_r),
                  .inputReady(rdy_r), .rdword(img_r), .lat_mode(lat_mode));
    Tb_Mem mem_d (.clk(clk), .rstn(reset_n), .readM(readM_d), .address(addr_d), .data(bus_d),
                  .inputReady(rdy_d), .rdword(img_d), .lat_mode(lat_mode));

    // ------------------------------------------------------------------ helpers
    function automatic [31:0] xs32(input [31:0] s);
        reg [31:0] x;
        begin
            x = s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5);
            xs32 = x;
        end
    endfunction

    function automatic [31:0] hash32(input [31:0] x);
        reg [31:0] h;
        begin
            h = x ^ (x >> 16); h = h * 32'h7FEB352D; h = h ^ (h >> 15); h = h * 32'h846CA68B; h = h ^ (h >> 16);
            hash32 = h;
        end
    endfunction

    function automatic [15:0] iR(input [5:0] f, input [1:0] s, input [1:0] t, input [1:0] d);
        iR = {4'hF, s, t, d, f};
    endfunction
    function automatic [15:0] iI(input [3:0] o, input [1:0] s, input [1:0] t, input [7:0] m);
        iI = {o, s, t, m};
    endfunction
    function automatic [15:0] iJ(input [3:0] o, input [11:0] a);
        iJ = {o, a};
    endfunction

    // constrained-random valid instruction for an address (never RWD/HLT/ENI/DSI, never BGZ/BLZ, never imm[5:0]==28)
    function automatic [15:0] rand_instr(input [15:0] addr, input [31:0] sd, input memops);
        reg [31:0] h1, h2;
        reg [4:0]  sel;
        reg [1:0]  rs, rt, rd;
        reg [2:0]  f;
        reg [7:0]  imm;
        reg [11:0] tgt;
        begin
            h1 = hash32({16'h0000, addr} ^ sd ^ 32'h9E3779B9);
            h2 = hash32(h1 ^ 32'h85EBCA6B);
            sel = h1[4:0]; rs = h1[6:5]; rt = h1[8:7]; rd = h1[10:9]; f = h1[13:11];
            imm = h2[7:0]; tgt = h2[19:8];
            if (imm[5:0] == 6'd28) imm[0] = 1'b1;
            if (tgt[5:0] == 6'd28) tgt[0] = 1'b1;
            if (sel <= 5'd9)       rand_instr = iR({3'b000, f}, rs, rt, rd);
            else if (sel <= 5'd12) rand_instr = iR(6'd28, rs, rt, rd);
            else if (sel == 5'd13) rand_instr = iR(6'd25, rs, rt, rd);
            else if (sel == 5'd14) rand_instr = iR(6'd26, rs, rt, rd);
            else if (sel <= 5'd17) rand_instr = iI(4'd4, rs, rt, imm);
            else if (sel <= 5'd19) rand_instr = iI(4'd5, rs, rt, imm);
            else if (sel <= 5'd21) rand_instr = iI(4'd6, rs, rt, imm);
            else if (sel == 5'd22) rand_instr = iI(4'd0, rs, rt, imm);
            else if (sel == 5'd23) rand_instr = iI(4'd1, rs, rt, imm);
            else if (sel == 5'd24) rand_instr = iJ(4'd9, tgt);
            else if (sel == 5'd25) rand_instr = iJ(4'd10, tgt);
            else if (sel <= 5'd28) rand_instr = memops ? iI(4'd7, rs, rt, imm) : iI(4'd4, rs, rt, imm);
            else                   rand_instr = memops ? iI(4'd8, rs, rt, imm) : iR({3'b000, f}, rs, rt, rd);
        end
    endfunction

    // directed images
    reg [15:0] prog [0:262143];
    reg        pv   [0:262143];

    function automatic [15:0] image(input [15:0] addr, input [2:0] mode, input [31:0] sd);
        reg [17:0] idx;
        begin
            if (mode == 3'd0)      image = rand_instr(addr, sd, 1'b0);
            else if (mode == 3'd1) image = rand_instr(addr, sd, 1'b1);
            else begin
                idx[17:16] = mode[1:0] - 2'd2;
                idx[15:0]  = addr;
                if (pv[idx]) image = prog[idx];
                else         image = rand_instr(addr, 32'h0F1E2D3C, 1'b0);
            end
        end
    endfunction

    // ------------------------------------------------------------------ program builder
    reg [1:0]  wimg;
    reg [15:0] wp;
    task automatic org(input [1:0] im, input [15:0] a);
        begin wimg = im; wp = a; end
    endtask
    task automatic emit(input [15:0] w);
        begin
            prog[{wimg, wp}] = w;
            pv[{wimg, wp}]   = 1'b1;
            wp = wp + 16'd1;
        end
    endtask
    task automatic wwd(input [1:0] r);
        begin emit(iR(6'd28, r, 2'd0, 2'd0)); end
    endtask
    // r = v (16 bit) with LHI + ADI (ADI sign extends its immediate)
    task automatic load16(input [1:0] r, input [15:0] v);
        reg [7:0] hi, lo;
        begin
            lo = v[7:0];
            hi = v[15:8] + (lo[7] ? 8'd1 : 8'd0);
            if (lo[5:0] == 6'd28) $display("tb build error: load16 immediate has low 6 bits == 28 (v=%h)", v);
            emit(iI(4'd6, r, r, hi));
            if (lo != 8'd0) emit(iI(4'd4, r, r, lo));
        end
    endtask

    reg [31:0] bseed;
    reg [15:0] pool [0:11];
    integer bi, bj, bk;
    reg [1:0] r_s, r_t, r_d;
    reg [15:0] va, vb;
    reg [15:0] p0, s0;

    // one conditional-branch case: r1 = va, r2 = vb, branch r1,r2 with offset +3 skipping two marker WWDs
    task automatic br_case(input [3:0] bop, input [15:0] v1, input [15:0] v2);
        begin
            load16(2'd1, v1);
            load16(2'd2, v2);
            emit(iI(bop, 2'd1, 2'd2, 8'd3));
            wwd(2'd0);                 // skipped when taken
            wwd(2'd3);                 // skipped when taken
            wwd(2'd1);                 // branch target / join point
            wwd(2'd2);
        end
    endtask

    task automatic build_d1;
        begin
            org(2'd0, 16'h0000);
            // registers start at 0 after reset
            emit(iI(4'd6, 2'd0, 2'd0, 8'h80));        // LHI r0 = 0x8000
            emit(iI(4'd4, 2'd1, 2'd1, 8'h7F));        // ADI r1 = 0 + 0x7F
            emit(iI(4'd5, 2'd2, 2'd2, 8'hA5));        // ORI r2 = 0 | sext(0xA5) = 0xFFA5
            emit(iI(4'd6, 2'd3, 2'd3, 8'h12));        // LHI r3 = 0x1200
            emit(iI(4'd5, 2'd3, 2'd3, 8'h34));        // ORI r3 = 0x1234
            wwd(2'd0); wwd(2'd1); wwd(2'd2); wwd(2'd3);
            // immediate instructions with all kinds of immediates
            emit(iI(4'd4, 2'd1, 2'd0, 8'h80)); wwd(2'd0);     // ADI r0 = r1 + (-128)
            emit(iI(4'd4, 2'd2, 2'd3, 8'hFF)); wwd(2'd3);     // ADI r3 = r2 - 1
            emit(iI(4'd4, 2'd3, 2'd1, 8'h7F)); wwd(2'd1);
            emit(iI(4'd5, 2'd0, 2'd2, 8'h7F)); wwd(2'd2);     // ORI with positive immediate
            emit(iI(4'd5, 2'd1, 2'd3, 8'h80)); wwd(2'd3);     // ORI with negative immediate: sign extended to 0xFF80
            emit(iI(4'd5, 2'd2, 2'd0, 8'h01)); wwd(2'd0);
            emit(iI(4'd5, 2'd3, 2'd1, 8'hFF)); wwd(2'd1);
            emit(iI(4'd6, 2'd0, 2'd2, 8'h00)); wwd(2'd2);     // LHI 0
            emit(iI(4'd6, 2'd0, 2'd3, 8'hFF)); wwd(2'd3);
            emit(iI(4'd6, 2'd1, 2'd0, 8'h80)); wwd(2'd0);
            emit(iI(4'd6, 2'd1, 2'd1, 8'h7F)); wwd(2'd1);
            // ALU functions: pool of interesting values
            pool[0] = 16'h0000; pool[1] = 16'h0001; pool[2] = 16'h7FFF; pool[3] = 16'h8000; pool[4] = 16'hFFFF; pool[5] = 16'h00FF;
            pool[6] = 16'hFF00; pool[7] = 16'h5555; pool[8] = 16'hAAAA; pool[9] = 16'h1234; pool[10] = 16'h8001; pool[11] = 16'hFFFE;
            bseed = 32'h13572468;
            for (bi = 0; bi < 8; bi = bi + 1) begin           // function 0..7
                for (bj = 0; bj < 4; bj = bj + 1) begin       // 4 rounds per function
                    bseed = xs32(bseed); load16(2'd0, pool[bseed[3:0] % 12]);
                    bseed = xs32(bseed); load16(2'd1, pool[bseed[3:0] % 12]);
                    bseed = xs32(bseed); load16(2'd2, pool[bseed[3:0] % 12]);
                    bseed = xs32(bseed); load16(2'd3, pool[bseed[3:0] % 12]);
                    for (bk = 0; bk < 6; bk = bk + 1) begin
                        bseed = xs32(bseed);
                        r_s = bseed[1:0]; r_t = bseed[3:2]; r_d = bseed[5:4];
                        emit(iR(bi[5:0], r_s, r_t, r_d));
                        wwd(r_d);
                        if (bk == 2) wwd(r_s);
                    end
                end
            end
            // explicit corner cases of the unary / shift functions
            load16(2'd0, 16'h8000); load16(2'd1, 16'h7FFF); load16(2'd2, 16'h0001); load16(2'd3, 16'hFFFF);
            emit(iR(6'd7, 2'd0, 2'd0, 2'd1)); wwd(2'd1);        // SHR (arithmetic) of 0x8000 -> 0xC000
            emit(iR(6'd7, 2'd2, 2'd0, 2'd2)); wwd(2'd2);        // SHR of 1 -> 0
            emit(iR(6'd7, 2'd3, 2'd0, 2'd3)); wwd(2'd3);        // SHR of 0xFFFF -> 0xFFFF
            load16(2'd0, 16'h8000); load16(2'd1, 16'h7FFF); load16(2'd2, 16'hC000); load16(2'd3, 16'h0000);
            emit(iR(6'd6, 2'd0, 2'd0, 2'd1)); wwd(2'd1);        // SHL 0x8000 -> 0
            emit(iR(6'd6, 2'd2, 2'd0, 2'd2)); wwd(2'd2);        // SHL 0xC000 -> 0x8000
            emit(iR(6'd5, 2'd0, 2'd0, 2'd3)); wwd(2'd3);        // TCP 0x8000 -> 0x8000
            load16(2'd0, 16'h0001); load16(2'd1, 16'h0000);
            emit(iR(6'd5, 2'd0, 2'd0, 2'd2)); wwd(2'd2);        // TCP 1 -> 0xFFFF
            emit(iR(6'd5, 2'd1, 2'd0, 2'd3)); wwd(2'd3);        // TCP 0 -> 0
            emit(iR(6'd4, 2'd1, 2'd0, 2'd2)); wwd(2'd2);        // NOT 0 -> 0xFFFF
            emit(iR(6'd1, 2'd1, 2'd0, 2'd3)); wwd(2'd3);        // SUB 0 - 1 -> 0xFFFF
            emit(iR(6'd0, 2'd2, 2'd2, 2'd1)); wwd(2'd1);        // ADD 0xFFFF + 0xFFFF
            // conditional branches, forward over two markers
            br_case(4'd1, 16'h0005, 16'h0005);   br_case(4'd1, 16'h0005, 16'h0006);   // BEQ
            br_case(4'd1, 16'h0000, 16'h0000);   br_case(4'd1, 16'h8000, 16'h8000);
            br_case(4'd1, 16'h8000, 16'h0000);   br_case(4'd1, 16'hFFFF, 16'h7FFF);
            br_case(4'd0, 16'h0005, 16'h0005);   br_case(4'd0, 16'h0005, 16'h0006);   // BNE
            br_case(4'd0, 16'h0000, 16'h0000);   br_case(4'd0, 16'h8000, 16'h0000);
            br_case(4'd0, 16'h1234, 16'h1235);   br_case(4'd0, 16'hFFFF, 16'hFFFF);
            br_case(4'd2, 16'h0001, 16'h0001);   br_case(4'd2, 16'h7FFF, 16'h0000);   // BGZ (rs >= 0 only)
            br_case(4'd2, 16'h0000, 16'h0000);   br_case(4'd2, 16'h0000, 16'h0001);
            br_case(4'd2, 16'h0100, 16'h0100);   br_case(4'd2, 16'h00FF, 16'hFFFF);
            br_case(4'd3, 16'h0000, 16'h0000);   br_case(4'd3, 16'h0001, 16'h0000);   // BLZ (rs >= 0 only: never taken)
            br_case(4'd3, 16'h7FFF, 16'h0001);   br_case(4'd3, 16'h0100, 16'h0100);
            // loops (backward branches)
            load16(2'd1, 16'h0003); load16(2'd2, 16'h0000);
            wwd(2'd1);                          // L1:
            emit(iI(4'd4, 2'd1, 2'd1, 8'hFF));  // r1 -= 1
            emit(iI(4'd2, 2'd1, 2'd2, 8'hFE));  // BGZ r1, -2  -> L1 while r1 > 0
            wwd(2'd1);
            load16(2'd1, 16'h0004); load16(2'd2, 16'h0000);
            emit(iI(4'd4, 2'd1, 2'd1, 8'hFF));  // L2: r1 -= 1
            wwd(2'd1);
            emit(iI(4'd0, 2'd1, 2'd2, 8'hFE));  // BNE r1, r2, -2  -> L2 while r1 != 0
            wwd(2'd2);
            load16(2'd1, 16'h0000); load16(2'd2, 16'h0001);
            emit(iI(4'd4, 2'd1, 2'd1, 8'h01));  // L3: r1 += 1
            wwd(2'd1);
            emit(iI(4'd1, 2'd1, 2'd2, 8'hFE));  // BEQ r1, r2, -2 -> taken once (r1 == 1)
            wwd(2'd1);
            // far forward branch (+127): the 126 words in between are never executed
            p0 = wp;
            emit(iI(4'd1, 2'd0, 2'd0, 8'h7F));  // BEQ r0, r0, +127 (always taken)
            wwd(2'd2);                           // never executed
            wp = p0 + 16'd127;
            wwd(2'd3);                           // landing pad, the program continues linearly after it
        end
    endtask

    // second part of D1 (kept separate to keep the far-backward-branch layout easy to follow)
    task automatic build_d1_tail;
        begin
            // far backward branch: s: JMP s+129 ; s+1: landing pad (WWD r3 ; JMP s+130) ; s+129: BEQ r0,r0,-128 ; s+130: continue
            s0 = wp;
            emit(iJ(4'd9, s0[11:0] + 12'd129));
            wwd(2'd3);
            emit(iJ(4'd9, s0[11:0] + 12'd130));
            wp = s0 + 16'd129;
            emit(iI(4'd1, 2'd0, 2'd0, 8'h80));   // BEQ r0,r0,-128 -> s0+1
            wwd(2'd0);
            // JMP / JAL / JPR / JRL in page 0x3000 (upper PC bits are kept by JMP/JAL)
            load16(2'd1, 16'h3000);
            emit(iR(6'd25, 2'd1, 2'd0, 2'd0));   // JPR r1 -> 0x3000
            org(2'd0, 16'h3000);
            emit(iJ(4'd9, 12'h040));             // JMP -> 0x3040
            org(2'd0, 16'h3040);
            emit(iJ(4'd10, 12'h080));            // JAL -> 0x3080, r3 = 0x3041
            wwd(2'd3);                           // 0x3041
            emit(iJ(4'd9, 12'h0C0));             // JMP -> 0x30C0
            org(2'd0, 16'h3080);
            wwd(2'd3);                           // link register value
            emit(iR(6'd25, 2'd3, 2'd0, 2'd0));   // JPR r3 -> 0x3041
            org(2'd0, 16'h30C0);
            load16(2'd1, 16'h30E0);
            emit(iR(6'd26, 2'd1, 2'd0, 2'd2));   // JRL rs=r1, rd=r2: r2 = pc+1, PC = 0x30E0
            wwd(2'd2);                           // return point
            wwd(2'd1);
            load16(2'd1, 16'h30F0);
            emit(iR(6'd26, 2'd1, 2'd0, 2'd1));   // JRL with rd == rs: r1 = pc+1, PC = 0x30F0
            wwd(2'd1);
            emit(iR(6'd25, 2'd2, 2'd0, 2'd0));   // JPR r2 -> back to the first return point (loops through the page)
            org(2'd0, 16'h30E0);
            wwd(2'd2);
            emit(iR(6'd25, 2'd2, 2'd0, 2'd0));   // JPR r2
            org(2'd0, 16'h30F0);
            wwd(2'd1);
            emit(iR(6'd25, 2'd1, 2'd0, 2'd0));   // JPR r1 (returns after the second JRL)
        end
    endtask

    // D3: program counter wrap-around (forward through 0xFFFF and backward through 0x0000)
    task automatic build_d3;
        begin
            org(2'd2, 16'h0000);
            emit(iI(4'd6, 2'd1, 2'd1, 8'h00));   // LHI r1 = 0
            emit(iI(4'd4, 2'd1, 2'd1, 8'hFE));   // ADI r1 = 0xFFFE
            wwd(2'd1);
            emit(iI(4'd1, 2'd0, 2'd0, 8'h80));   // BEQ r0,r0,-128 at 0x0003 -> 0xFF83
            org(2'd2, 16'hFF83);
            wwd(2'd2);
            emit(iR(6'd25, 2'd1, 2'd0, 2'd0));   // JPR r1 -> 0xFFFE
            org(2'd2, 16'hFFFE);
            emit(iI(4'd4, 2'd2, 2'd2, 8'h01));   // r2 += 1
            wwd(2'd2);                           // 0xFFFF ; next PC wraps to 0x0000
        end
    endtask

    // D2: memory instructions
    task automatic build_d2;
        integer q;
        begin
            org(2'd1, 16'h0000);
            // data region 0x0100..0x03FF
            for (q = 16'h0100; q < 16'h0400; q = q + 1) begin
                prog[{2'd1, q[15:0]}] = (q[15:0] * 16'h9E37) ^ 16'h5A5A;
                pv[{2'd1, q[15:0]}]   = 1'b1;
            end
            load16(2'd1, 16'h0200);
            emit(iI(4'd7, 2'd1, 2'd2, 8'h00)); wwd(2'd2);            // LWD r2 <- [r1+0]
            emit(iI(4'd7, 2'd1, 2'd3, 8'h01)); wwd(2'd3);            // LWD r3 <- [r1+1]
            emit(iI(4'd7, 2'd1, 2'd0, 8'h10)); wwd(2'd0);            // LWD r0 <- [r1+16]
            emit(iI(4'd7, 2'd1, 2'd2, 8'h7F)); wwd(2'd2);            // +127
            emit(iI(4'd7, 2'd1, 2'd3, 8'h80)); wwd(2'd3);            // -128
            emit(iI(4'd7, 2'd1, 2'd0, 8'hFF)); wwd(2'd0);            // -1
            // stores
            emit(iI(4'd8, 2'd1, 2'd2, 8'h00));                       // SWD [r1+0] <- r2
            emit(iI(4'd8, 2'd1, 2'd3, 8'h05));                       // SWD [r1+5] <- r3
            emit(iI(4'd8, 2'd1, 2'd0, 8'hFE));                       // SWD [r1-2] <- r0
            emit(iI(4'd8, 2'd1, 2'd1, 8'h01));                       // SWD [r1+1] <- r1 (rs == rt)
            emit(iI(4'd8, 2'd2, 2'd3, 8'h7F));                       // SWD [r2+127] <- r3 (other base register)
            // load/store with computed values, load into the base register itself
            emit(iR(6'd0, 2'd2, 2'd3, 2'd2)); wwd(2'd2);             // r2 = r2 + r3
            emit(iI(4'd8, 2'd1, 2'd2, 8'h09));                       // SWD [r1+9] <- r2
            emit(iI(4'd7, 2'd1, 2'd1, 8'h04)); wwd(2'd1);            // LWD r1 <- [r1+4]  (rt == rs)
            load16(2'd1, 16'h0230);
            emit(iI(4'd7, 2'd1, 2'd1, 8'h00));                       // LWD r1 <- [r1+0]
            wwd(2'd1);
            // loads feeding branches: equal and unequal
            load16(2'd1, 16'h0240);
            emit(iI(4'd7, 2'd1, 2'd2, 8'h00));
            emit(iI(4'd7, 2'd1, 2'd3, 8'h00));
            emit(iI(4'd1, 2'd2, 2'd3, 8'h03)); wwd(2'd0); wwd(2'd1); wwd(2'd2);      // BEQ taken (same word)
            emit(iI(4'd7, 2'd1, 2'd3, 8'h01));
            emit(iI(4'd1, 2'd2, 2'd3, 8'h03)); wwd(2'd0); wwd(2'd1); wwd(2'd3);      // BEQ not taken
            // loop with loads and stores
            load16(2'd1, 16'h0280); load16(2'd2, 16'h0004);
            emit(iI(4'd7, 2'd1, 2'd3, 8'h00));                       // L: LWD r3 <- [r1]
            wwd(2'd3);
            emit(iI(4'd8, 2'd1, 2'd3, 8'h20));                       // SWD [r1+32] <- r3
            emit(iI(4'd4, 2'd1, 2'd1, 8'h01));                       // r1 += 1
            emit(iI(4'd4, 2'd2, 2'd2, 8'hFF));                       // r2 -= 1
            emit(iI(4'd2, 2'd2, 2'd0, 8'hFB));                       // BGZ r2, -5 -> L
            // address wrap-around
            load16(2'd1, 16'hFFF0);
            emit(iI(4'd7, 2'd1, 2'd2, 8'h20)); wwd(2'd2);            // 0xFFF0 + 0x20 -> 0x0010
            emit(iI(4'd8, 2'd1, 2'd2, 8'h7F));                       // 0xFFF0 + 0x7F -> 0x006F
            emit(iI(4'd7, 2'd1, 2'd3, 8'h80)); wwd(2'd3);            // 0xFFF0 - 0x80 = 0xFF70 (unprogrammed word)
            // mixed arithmetic around memory operations
            emit(iR(6'd0, 2'd2, 2'd3, 2'd0)); wwd(2'd0);
            emit(iI(4'd8, 2'd3, 2'd0, 8'h11));
            emit(iR(6'd1, 2'd0, 2'd2, 2'd1)); wwd(2'd1);
            emit(iI(4'd7, 2'd0, 2'd1, 8'h00)); wwd(2'd1);
            emit(iJ(4'd9, wp[11:0]));                                // JMP self (idle loop)
        end
    endtask

    // ------------------------------------------------------------------ comparison
    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;
    integer since_rel = 0;

    always @(posedge clk) begin
        if (reset_n !== 1'b1) since_rel = 0;
        else if (since_rel < 1000) since_rel = since_rel + 1;
    end

    task automatic check_lock;
        reg [64:0] tr, td;
        begin
            if (chk_en && (lock_all || reset_n !== 1'b1 || since_rel < 2)) begin
                tr = {readM_r, addr_r, outp_r, num_r, bus_r};
                td = {readM_d, addr_d, outp_d, num_d, bus_d};
                samples = samples + 1;
                if (tr !== td) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH(lock) t=%0t rst=%b ref{readM,addr,outp,num,bus}=%b %h %h %h %h dut=%b %h %h %h %h",
                                 $time, reset_n, readM_r, addr_r, outp_r, num_r, bus_r, readM_d, addr_d, outp_d, num_d, bus_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check_lock; end
    always @(negedge clk) begin #2; check_lock; end

    // event streams
    reg [15:0] outq_r [0:2047];
    reg [15:0] outq_d [0:2047];
    reg [15:0] numq_r [0:2047];
    reg [15:0] numq_d [0:2047];
    integer no_r = 0, no_d = 0, nn_r = 0, nn_d = 0;
    integer p_mem = 0, p_out = 0, p_num = 0;
    reg [15:0] lastnum_r = 16'd0, lastnum_d = 16'd0;

    task automatic cmp_streams;
        begin
            while (p_mem < mem_r.ev_n && p_mem < mem_d.ev_n && p_mem < 4096) begin
                samples = samples + 1;
                if ({mem_r.ev_k[p_mem], mem_r.ev_a[p_mem], mem_r.ev_d[p_mem]} !==
                    {mem_d.ev_k[p_mem], mem_d.ev_a[p_mem], mem_d.ev_d[p_mem]}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH(bus txn #%0d) t=%0t ref %s addr=%h data=%h  dut %s addr=%h data=%h", p_mem, $time,
                                 mem_r.ev_k[p_mem] ? "WR" : "RD", mem_r.ev_a[p_mem], mem_r.ev_d[p_mem],
                                 mem_d.ev_k[p_mem] ? "WR" : "RD", mem_d.ev_a[p_mem], mem_d.ev_d[p_mem]);
                end
                p_mem = p_mem + 1;
            end
            while (p_out < no_r && p_out < no_d && p_out < 2048) begin
                samples = samples + 1;
                if (outq_r[p_out] !== outq_d[p_out]) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH(output_port #%0d) t=%0t ref=%h dut=%h", p_out, $time, outq_r[p_out], outq_d[p_out]);
                end
                p_out = p_out + 1;
            end
            while (p_num < nn_r && p_num < nn_d && p_num < 2048) begin
                samples = samples + 1;
                if (numq_r[p_num] !== numq_d[p_num]) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH(num_inst #%0d) t=%0t ref=%h dut=%h", p_num, $time, numq_r[p_num], numq_d[p_num]);
                end
                p_num = p_num + 1;
            end
        end
    endtask

    // pre-edge sampling of output_port / num_inst events (+9), then compare the streams
    always @(negedge clk) begin
        #4;
        if (chk_en && reset_n === 1'b1) begin
            if (outp_r !== 16'bz) begin if (no_r < 2048) outq_r[no_r] = outp_r; no_r = no_r + 1; end
            if (outp_d !== 16'bz) begin if (no_d < 2048) outq_d[no_d] = outp_d; no_d = no_d + 1; end
            if (num_r !== lastnum_r) begin if (nn_r < 2048) numq_r[nn_r] = num_r; nn_r = nn_r + 1; lastnum_r = num_r; end
            if (num_d !== lastnum_d) begin if (nn_d < 2048) numq_d[nn_d] = num_d; nn_d = nn_d + 1; lastnum_d = num_d; end
            cmp_streams;
        end
    end

    task automatic seg_end;
        begin
            cmp_streams;
            if (chk_en && !lock_all) begin
                samples = samples + 1;
                if (mem_d.ev_n * 3 + 4 < mem_r.ev_n || nn_d * 3 + 4 < nn_r) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH(progress) t=%0t ref txns=%0d insts=%0d  dut txns=%0d insts=%0d",
                                 $time, mem_r.ev_n, nn_r, mem_d.ev_n, nn_d);
                end
            end
            no_r = 0; no_d = 0; nn_r = 0; nn_d = 0; p_mem = 0; p_out = 0; p_num = 0;
            mem_r.ev_n = 0; mem_d.ev_n = 0; lastnum_r = 16'd0; lastnum_d = 16'd0;
        end
    endtask

    // ------------------------------------------------------------------ stimulus
    task automatic step;
        begin @(posedge clk); #3; end
    endtask
    task automatic steps(input integer n);
        begin repeat (n) step; end
    endtask
    task automatic hold_reset(input integer n);
        begin reset_n = 1'b0; steps(n); reset_n = 1'b1; end
    endtask
    task automatic glitch;                       // asynchronous reset pulse without a clock edge inside
        begin reset_n = 1'b0; #1.5; reset_n = 1'b1; end
    endtask

    reg [31:0] sseed = 32'hCAFE1234;
    task automatic run_cfg(input [2:0] im, input [31:0] sd, input [2:0] lm, input lk, input integer ncyc, input integer nrst);
        integer left, rc, chunk, hl;
        begin
            seg_end;
            reset_n = 1'b0;
            img_mode = im; img_seed = sd; lat_mode = lm; lock_all = lk;
            steps(2);
            reset_n = 1'b1;
            left = ncyc; rc = nrst;
            while (left > 0) begin
                if (rc > 0) begin
                    sseed = xs32(sseed);
                    chunk = 20 + (sseed[15:0] % (2 * ncyc / (nrst + 1) + 1));
                    if (chunk > left) chunk = left;
                end else chunk = left;
                steps(chunk);
                left = left - chunk;
                if (rc > 0 && left > 0) begin
                    rc = rc - 1;
                    seg_end;
                    sseed = xs32(sseed);
                    if (sseed[2:0] == 3'd0) glitch;
                    else begin
                        hl = 1 + (sseed[5:3] % 3);
                        hold_reset(hl);
                    end
                end
            end
        end
    endtask

    integer ri;
    initial begin
        reset_n = 1'b0; img_mode = 3'd2; img_seed = 32'd0; lat_mode = 3'd0; lock_all = 1'b1;
        for (ri = 0; ri < 262144; ri = ri + 1) pv[ri] = 1'b0;
        build_d1; build_d1_tail; build_d2; build_d3;
        @(posedge clk); #3;
        chk_en = 1'b1;
        // ---------------- runs without LWD/SWD: full lock-step ----------------
        run_cfg(3'd2, 32'd0, 3'd0, 1'b1, 2200, 0);       // directed D1 (all instruction types), fastest memory
        run_cfg(3'd2, 32'd0, 3'd1, 1'b1, 3200, 0);
        run_cfg(3'd2, 32'd0, 3'd2, 1'b1, 4200, 0);
        run_cfg(3'd2, 32'd0, 3'd3, 1'b1, 3600, 0);       // pseudo-random latencies 0..3
        run_cfg(3'd2, 32'd0, 3'd4, 1'b1, 4700, 0);       // pseudo-random latencies 0..6
        run_cfg(3'd2, 32'd0, 3'd0, 1'b1, 2500, 4);       // D1 interrupted by asynchronous resets
        run_cfg(3'd2, 32'd0, 3'd3, 1'b1, 2500, 3);
        run_cfg(3'd4, 32'd0, 3'd0, 1'b1, 400, 0);        // PC wrap-around
        run_cfg(3'd4, 32'd0, 3'd3, 1'b1, 500, 1);
        for (ri = 1; ri <= 20; ri = ri + 1)
            run_cfg(3'd0, 32'h1000 + ri * 32'h9E37, ri % 5, 1'b1, 600 + 40 * (ri % 4), 2);
        // ---------------- runs with LWD/SWD: transaction-level checking ----------------
        run_cfg(3'd3, 32'd0, 3'd0, 1'b0, 700, 0);        // directed D2
        run_cfg(3'd3, 32'd0, 3'd1, 1'b0, 900, 0);
        run_cfg(3'd3, 32'd0, 3'd2, 1'b0, 1200, 1);
        run_cfg(3'd3, 32'd0, 3'd3, 1'b0, 1400, 1);
        run_cfg(3'd3, 32'd0, 3'd4, 1'b0, 1800, 1);
        for (ri = 1; ri <= 20; ri = ri + 1)
            run_cfg(3'd1, 32'h2000 + ri * 32'h7A31, (ri + 2) % 5, 1'b0, 600 + 40 * (ri % 4), 2);
        seg_end;
        chk_en = 1'b0;          // the events that follow belong to a segment that is not closed by a reset
        steps(2);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
