`timescale 1ns/1ps
// =====================================================================================================
// Testbench for the simplified 16-bit CPU (TopModule).  No Control/RF/ALU modules are defined here: the
// candidate brings them (as instructed); RefModule uses private Ref_ copies.
//
// Each test case instantiates one RefModule and one TopModule, each with its own private memory model
// (tb_env) so that the shared `data` bus of one CPU never interacts with the other.
//
//  MODE 1 (lock-step, cycle exact) - programs without LWD/SWD.  Checked at every 1 ns sample (x.5 ns):
//      readM, num_inst, output_port (=== incl. 16'bz), and address (while reset_n=1).
//      Covers: asynchronous reset (also short glitches inside a cycle), fetch with 0..3 wait states,
//      exactly one execute cycle for non-memory instructions, address=PC, readM=0 in the execute cycle,
//      readM=1 as soon as reset_n is high, num_inst/PC update on the edge that starts the next fetch,
//      output_port driven only in the WWD execute cycle.
//  MODE 2 (transaction level) - programs with LWD/SWD.  The number of cycles spent in the memory stage
//      is not specified, so only the ordered stream of externally visible events is compared:
//        read accesses (address, data returned)  [instruction fetches and LWD],
//        write accesses (address, data driven by the CPU)  [SWD],
//        WWD outputs (num_inst, value).
//      Memory model: read request = readM=1; write request = readM=0 while the CPU drives `data`;
//      inputReady is returned after LAT_R / LAT_W cycles of a stable request (LAT_W >= 1).
//      Writes to addresses below 16'h8000 are acknowledged but ignored (program area is protected).
//  Not tested (not specified): JPR/JRL/RWD/HLT/ENI/DSI, undefined opcodes, BGZ/BLZ with negative rs
//      (the provided ALU compares unsigned), I-type/JAL words whose low 6 bits equal 28 (the provided
//      Control mistakes them for WWD), anything while a request is outstanding across a reset.
// =====================================================================================================

module tb_env #(parameter IS_REF = 0, parameter LAT_R = 0, parameter LAT_W = 1,
                parameter [15:0] WLO = 16'h8000, parameter ECAP = 4096, parameter MEMN = 65536)
    (input clk, input reset_n,
     output readM, output [15:0] address, output [15:0] num_inst, output [15:0] output_port);

    tri  [15:0] data;
    wire        inputReady;

    generate
        if (IS_REF) begin : g_ref
            RefModule cpu (.readM(readM), .address(address), .data(data), .inputReady(inputReady),
                           .reset_n(reset_n), .clk(clk), .num_inst(num_inst), .output_port(output_port));
        end else begin : g_dut
            TopModule cpu (.readM(readM), .address(address), .data(data), .inputReady(inputReady),
                           .reset_n(reset_n), .clk(clk), .num_inst(num_inst), .output_port(output_port));
        end
    endgenerate

    // ------------------------------ memory model ------------------------------
    reg [15:0] mem [0:MEMN-1];
    integer    mi;
    initial begin   // default contents (the test case overwrites the program area 0.5 ns later)
        for (mi = 0; mi < MEMN; mi = mi + 1) mem[mi] = (mi * 16'h9E37) ^ (mi >> 3) ^ 16'hA5C3;
    end
    reg  [1:0] last_t = 0;
    reg [15:0] last_a = 0;
    integer    cnt = 0;
    reg        served = 0;
    reg  [1:0] sv_t = 0;
    reg [15:0] sv_a = 0;

    wire       wr_req = (!readM) && (data !== 16'bz);
    wire [1:0] t      = readM ? 2'd1 : (wr_req ? 2'd2 : 2'd0);
    wire       same   = (t == last_t) && (address === last_a);
    wire [31:0] lat   = (t == 2'd2) ? LAT_W : LAT_R;
    wire [31:0] eff   = same ? cnt : 0;
    wire       ready  = (t != 2'd0) && (eff >= lat);

    assign inputReady = ready;
    assign data       = (readM && ready) ? mem[address] : 16'bz;

    // ------------------------------ event recorder ------------------------------
    reg [35:0] ev [0:ECAP-1];
    integer    ev_n = 0;
    reg        wprev = 0;
    wire       drv = (output_port !== 16'bz);

    task rec(input [35:0] v);
        begin
            if (ev_n < ECAP) begin ev[ev_n] = v; ev_n = ev_n + 1; end
        end
    endtask

    always @(posedge clk) begin
        if (t != 2'd0) cnt <= same ? cnt + 1 : 1; else cnt <= 0;
        last_t <= t;
        last_a <= address;
        if (ready) begin
            if (!(served && sv_t == t && sv_a === address)) begin
                if (t == 2'd1) rec({4'd1, address, mem[address]});
                else begin
                    rec({4'd2, address, data});
                    if (address >= WLO) mem[address] <= data;
                end
                served <= 1; sv_t <= t; sv_a <= address;
            end
        end else served <= 0;
        wprev <= drv;
        if (drv && !wprev) rec({4'd3, num_inst, output_port});
    end
endmodule

module tb_cpu_case #(parameter MODE = 1, parameter LAT_R = 0, parameter LAT_W = 1, parameter KIND = 0,
                     parameter [31:0] SEED = 32'h1, parameter NRESET = 0, parameter NCYC = 6000,
                     parameter NEV = 1500, parameter ID = 0);
    reg clk = 0;
    always #5 clk = ~clk;                      // posedge at 5, 15, ...
    reg reset_n = 1;

    wire        rm_r, rm_d;
    wire [15:0] ad_r, ad_d, ni_r, ni_d, op_r, op_d;

    localparam MEMN = (MODE == 1) ? 8192 : 65536;
    localparam SW   = 6144;                    // words of generated program ("soup") area
    tb_env #(.IS_REF(1), .LAT_R(LAT_R), .LAT_W(LAT_W), .MEMN(MEMN)) env_r
        (.clk(clk), .reset_n(reset_n), .readM(rm_r), .address(ad_r), .num_inst(ni_r), .output_port(op_r));
    tb_env #(.IS_REF(0), .LAT_R(LAT_R), .LAT_W(LAT_W), .MEMN(MEMN)) env_d
        (.clk(clk), .reset_n(reset_n), .readM(rm_d), .address(ad_d), .num_inst(ni_d), .output_port(op_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     done    = 0;
    integer cmp_i   = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                if (MODE == 1) begin
                    samples = samples + 1;
                    if ({rm_r, ni_r, op_r} !== {rm_d, ni_d, op_d} || (reset_n && (ad_r !== ad_d))) begin
                        errors = errors + 1;
                        if (errors <= 6)
                            $display("MISMATCH case%0d t=%0t reset_n=%b readM %b/%b address %h/%h num_inst %0d/%0d output_port %h/%h (ref/dut)",
                                     ID, $time, reset_n, rm_r, rm_d, ad_r, ad_d, ni_r, ni_d, op_r, op_d);
                    end
                end else begin
                    while (cmp_i < NEV && cmp_i < env_r.ev_n && cmp_i < env_d.ev_n) begin
                        samples = samples + 1;
                        if (env_r.ev[cmp_i] !== env_d.ev[cmp_i]) begin
                            errors = errors + 1;
                            if (errors <= 6)
                                $display("MISMATCH case%0d event %0d t=%0t (type,a,d) ref=%h dut=%h",
                                         ID, cmp_i, $time, env_r.ev[cmp_i], env_d.ev[cmp_i]);
                        end
                        cmp_i = cmp_i + 1;
                    end
                end
            end
        end
    end

    // ------------------------------ random numbers ------------------------------
    reg [31:0] gl = SEED;
    reg [31:0] ml = SEED ^ 32'h9E3779B9;
    function [31:0] grnd(input dummy);
        begin
            gl = gl ^ (gl << 13); gl = gl ^ (gl >> 17); gl = gl ^ (gl << 5);
            grnd = gl;
        end
    endfunction
    function integer mrnd(input integer m);
        begin
            ml = ml ^ (ml << 13); ml = ml ^ (ml >> 17); ml = ml ^ (ml << 5);
            mrnd = (ml >> 8) % m;
        end
    endfunction

    // ------------------------------ program image ------------------------------
    localparam [3:0] O_BNE = 0, O_BEQ = 1, O_BGZ = 2, O_BLZ = 3, O_ADI = 4, O_ORI = 5, O_LHI = 6,
                     O_LWD = 7, O_SWD = 8, O_JMP = 9, O_JAL = 10, O_R = 15;
    localparam [5:0] F_ADD = 0, F_SUB = 1, F_AND = 2, F_ORR = 3, F_NOT = 4, F_TCP = 5, F_SHL = 6, F_SHR = 7,
                     F_WWD = 28;

    reg [15:0] image [0:SW-1];
    integer    pw;

    function [15:0] fR(input [5:0] f, input [1:0] rs, input [1:0] rt, input [1:0] rd);
        fR = {4'd15, rs, rt, rd, f};
    endfunction
    function [15:0] fI(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] im);
        fI = {op, rs, rt, im};
    endfunction
    function [15:0] fJ(input [3:0] op, input [11:0] tg);
        fJ = {op, tg};
    endfunction

    // non-R words must never have 28 in their low 6 bits (the provided Control would treat them as WWD)
    task emit(input [15:0] w);
        begin
            if (w[15:12] != 4'd15 && w[5:0] == 6'd28) w[0] = 1'b1;
            image[pw] = w;
            pw = pw + 1;
        end
    endtask
    task emit_wwd(input [1:0] r); begin emit(fR(F_WWD, r, 2'd0, 2'd0)); end endtask
    task pad_jump(input integer jd);   // make sure the jump target does not end with 28 in the low 6 bits
        begin
            while ((((pw + jd) & 63) == 28) || ((pw & 63) == 28)) emit_wwd(2'd0);
        end
    endtask

    // random instruction "soup". kind 0: no memory instructions. 1: memory instructions with r0 as protected base
    // register (r0 = 16'h8040) and small signed offsets. 2: memory instructions with arbitrary registers.
    function [15:0] gen_inst(input integer kind);
        reg [31:0] r, r2;
        integer pct;
        reg [1:0] x, y, z, dz;
        reg [7:0] im, bim, mim;
        reg [11:0] tg;
        reg [2:0] f;
        reg [15:0] w;
        begin
            r = grnd(0); r2 = grnd(0);
            pct = r[23:16] % 100;
            x = r[1:0]; y = r[3:2]; z = r[5:4];
            dz = (kind == 1) ? (2'd1 + (r[5:4] % 3)) : r[5:4];
            im = r[15:8]; tg = r2[11:0]; f = r2[18:16];
            mim = {r[14], r[14:8]};
            if (r2[21:20] == 2'd0) bim = 8'hFF - {4'd0, r2[3:0]};
            else                   bim = 8'd1 + {3'd0, r2[4:0]};
            w = 16'd0;
            if (kind == 0) begin
                if      (pct < 40) w = {4'd15, x, y, dz, 3'b000, f};
                else if (pct < 52) w = {4'd15, x, y, z, 6'd28};
                else if (pct < 64) w = {4'd4, x, dz, im};
                else if (pct < 71) w = {4'd5, x, dz, im};
                else if (pct < 79) w = {4'd6, x, dz, im};
                else if (pct < 86) w = {(r[24] ? 4'd0 : 4'd1), x, y, bim};
                else if (pct < 91) w = {4'd9, tg};
                else if (pct < 95) w = {4'd10, tg};
                else               w = {4'd4, x, dz, im};
            end else begin
                if      (pct < 28) w = {4'd15, x, y, dz, 3'b000, f};
                else if (pct < 38) w = {4'd15, x, y, z, 6'd28};
                else if (pct < 48) w = {4'd4, x, dz, im};
                else if (pct < 53) w = {4'd5, x, dz, im};
                else if (pct < 58) w = {4'd6, x, dz, im};
                else if (pct < 66) w = (kind == 1) ? {4'd7, 2'd0, dz, mim} : {4'd7, x, z, im};
                else if (pct < 76) w = (kind == 1) ? {4'd8, 2'd0, y, mim}  : {4'd8, x, y, im};
                else if (pct < 84) w = {(r[24] ? 4'd0 : 4'd1), x, y, bim};
                else if (pct < 89) w = {4'd9, tg};
                else if (pct < 92) w = {4'd10, tg};
                else               w = {4'd4, x, dz, im};
            end
            if (w[15:12] != 4'd15 && w[5:0] == 6'd28) w[0] = 1'b1;
            gen_inst = w;
        end
    endfunction

    // directed program for lock-step mode (no memory instructions)
    task build_d1;
        integer f, a, b, i;
        begin
            emit_wwd(0); emit_wwd(1); emit_wwd(2); emit_wwd(3);   // register file must be all zero after reset
            emit(fI(O_LHI, 2'd0, 2'd0, 8'h12));          // r0 = 0x1200
            emit(fI(O_ORI, 2'd0, 2'd0, 8'h34));          // r0 = 0x1234
            emit(fI(O_ADI, 2'd0, 2'd1, 8'h7F));          // r1 = r0 + 0x7f
            emit(fI(O_LHI, 2'd0, 2'd2, 8'h80));          // r2 = 0x8000
            emit(fI(O_ADI, 2'd2, 2'd3, 8'hFF));          // r3 = r2 - 1 = 0x7FFF
            emit_wwd(0); emit_wwd(1); emit_wwd(2); emit_wwd(3);
            // R-type sweep: every function on every (rs, rt) pair, destination varies
            for (f = 0; f < 8; f = f + 1) begin
                emit(fI(O_LHI, 2'd0, 2'd0, 8'h91 + 8'd13 * f[7:0]));
                emit(fI(O_ADI, 2'd0, 2'd1, 8'h7F - 8'd9 * f[7:0]));
                emit(fI(O_LHI, 2'd0, 2'd2, 8'h80 + f[7:0]));
                emit(fI(O_ADI, 2'd2, 2'd3, 8'hFF - f[7:0]));
                for (a = 0; a < 4; a = a + 1)
                    for (b = 0; b < 4; b = b + 1) begin
                        emit(fR(f[5:0], a[1:0], b[1:0], a[1:0] + b[1:0] + f[1:0]));
                        emit_wwd(a[1:0] + b[1:0] + f[1:0]);
                    end
            end
            // immediates (sign extension)
            emit(fI(O_LHI, 2'd0, 2'd2, 8'h40));
            emit(fI(O_LHI, 2'd0, 2'd3, 8'h0F));
            emit(fI(O_ORI, 2'd3, 2'd3, 8'h05));
            for (i = 0; i < 12; i = i + 1) begin
                case (i)
                    0: a = 8'h00;  1: a = 8'h01;  2: a = 8'h7F;  3: a = 8'h80;  4: a = 8'hFF;  5: a = 8'hA5;
                    6: a = 8'hFE;  7: a = 8'h55;  8: a = 8'h40;  9: a = 8'hC1; 10: a = 8'h81; default: a = 8'h3F;
                endcase
                emit(fI(O_ADI, 2'd2, 2'd1, a[7:0])); emit_wwd(1);
                emit(fI(O_ORI, 2'd3, 2'd1, a[7:0])); emit_wwd(1);
                emit(fI(O_LHI, 2'd3, 2'd1, a[7:0])); emit_wwd(1);
            end
            // branches (r0 = 0, r1 = r2 = 5, r3 = 7). rs = r1 > 0 and r0 = 0 only for BGZ/BLZ.
            emit(fI(O_LHI, 2'd0, 2'd0, 8'h00));
            emit(fI(O_ADI, 2'd0, 2'd1, 8'h05));
            emit(fI(O_ADI, 2'd0, 2'd2, 8'h05));
            emit(fI(O_ADI, 2'd0, 2'd3, 8'h07));
            emit(fI(O_BEQ, 2'd1, 2'd2, 8'h03)); emit_wwd(1); emit_wwd(1); emit_wwd(2);   // taken
            emit(fI(O_BEQ, 2'd1, 2'd3, 8'h03)); emit_wwd(1); emit_wwd(2); emit_wwd(3);   // not taken
            emit(fI(O_BNE, 2'd1, 2'd3, 8'h03)); emit_wwd(1); emit_wwd(1); emit_wwd(3);   // taken
            emit(fI(O_BNE, 2'd1, 2'd2, 8'h03)); emit_wwd(1); emit_wwd(2); emit_wwd(3);   // not taken
            emit(fI(O_BGZ, 2'd1, 2'd0, 8'h03)); emit_wwd(1); emit_wwd(1); emit_wwd(2);   // r1 = 5 > 0: taken
            emit(fI(O_BGZ, 2'd0, 2'd0, 8'h03)); emit_wwd(1); emit_wwd(2); emit_wwd(3);   // r0 = 0: not taken
            emit(fI(O_BLZ, 2'd1, 2'd0, 8'h03)); emit_wwd(1); emit_wwd(2); emit_wwd(3);   // 5 < 0 false
            emit(fI(O_BLZ, 2'd0, 2'd0, 8'h03)); emit_wwd(1); emit_wwd(2); emit_wwd(3);   // 0 < 0 false
            emit(fI(O_BEQ, 2'd1, 2'd2, 8'h01)); emit_wwd(3);                           // offset +1
            emit(fI(O_BEQ, 2'd1, 2'd2, 8'h08)); for (i = 0; i < 7; i = i + 1) emit_wwd(1); emit_wwd(2);
            emit(fI(O_BNE, 2'd0, 2'd3, 8'h20)); for (i = 0; i < 31; i = i + 1) emit_wwd(3); emit_wwd(2);
            // counted loop with backward BNE: r1 = 3; L: r1 -= 1; WWD r1; BNE r1,r0,-2
            emit(fI(O_ADI, 2'd0, 2'd1, 8'h03));
            emit(fI(O_ADI, 2'd1, 2'd1, 8'hFF)); emit_wwd(1); emit(fI(O_BNE, 2'd1, 2'd0, 8'hFE));
            // backward BEQ taken once: r2 = 0; L: r2 += 1; r3 = r2 - 1; BEQ r3,r0,-2 (taken while r3 == 0)
            emit(fI(O_ADI, 2'd0, 2'd2, 8'h00));
            emit(fI(O_ADI, 2'd2, 2'd2, 8'h01)); emit(fI(O_ADI, 2'd2, 2'd3, 8'hFF)); emit(fI(O_BEQ, 2'd3, 2'd0, 8'hFE));
            emit_wwd(2); emit_wwd(3);
            // jumps
            pad_jump(3); emit(fJ(O_JMP, pw[11:0] + 12'd3)); emit_wwd(1); emit_wwd(1); emit_wwd(2);
            pad_jump(3); emit(fJ(O_JAL, pw[11:0] + 12'd3)); emit_wwd(1); emit_wwd(1); emit_wwd(3);   // r3 = address of JAL + 1
            pad_jump(5); emit(fJ(O_JAL, pw[11:0] + 12'd5)); emit_wwd(0); emit_wwd(0); emit_wwd(0); emit_wwd(0); emit_wwd(3);
            pad_jump(2); emit(fJ(O_JMP, pw[11:0] + 12'd2)); emit_wwd(0); emit_wwd(3);
            emit(fJ(O_JMP, 12'h100));
        end
    endtask

    // directed program for the memory mode
    task build_d2;
        begin
            emit(fI(O_LHI, 2'd0, 2'd0, 8'h80));       // r0 = 0x8000
            emit(fI(O_ADI, 2'd0, 2'd0, 8'h40));       // r0 = 0x8040 (base)
            emit(fI(O_ADI, 2'd0, 2'd1, 8'h11));       // r1 = 0x8051
            emit(fI(O_ADI, 2'd1, 2'd2, 8'h22));       // r2 = 0x8073
            emit(fI(O_ADI, 2'd2, 2'd3, 8'hE0));       // r3 = 0x8053
            emit(fI(O_SWD, 2'd0, 2'd1, 8'h00));       // mem[0x8040] = r1
            emit(fI(O_SWD, 2'd0, 2'd2, 8'h01));       // mem[0x8041] = r2
            emit(fI(O_SWD, 2'd0, 2'd3, 8'hFF));       // mem[0x803F]... is below 0x8040 (negative offset)
            emit(fI(O_SWD, 2'd0, 2'd1, 8'h3F));       // mem[0x807F]
            emit(fI(O_SWD, 2'd0, 2'd2, 8'hC0));       // mem[0x8000]
            emit(fI(O_LWD, 2'd0, 2'd1, 8'h01)); emit_wwd(1);
            emit(fI(O_LWD, 2'd0, 2'd2, 8'h00)); emit_wwd(2);
            emit(fI(O_LWD, 2'd0, 2'd3, 8'hFF)); emit_wwd(3);
            emit(fI(O_LWD, 2'd0, 2'd2, 8'h3F)); emit_wwd(2);
            emit(fI(O_LWD, 2'd0, 2'd1, 8'hC0)); emit_wwd(1);
            emit(fI(O_SWD, 2'd0, 2'd3, 8'h80));       // 0x7FC0: protected, acknowledged but ignored
            emit(fI(O_LWD, 2'd0, 2'd2, 8'h80)); emit_wwd(2);
            emit(fI(O_ADI, 2'd0, 2'd1, 8'h02));       // r1 = 0x8042
            emit(fI(O_SWD, 2'd0, 2'd1, 8'h02));       // mem[0x8042] = 0x8042
            emit(fI(O_LWD, 2'd1, 2'd2, 8'h00)); emit_wwd(2);
            emit(fI(O_LWD, 2'd2, 2'd2, 8'h01)); emit_wwd(2);
            emit(fI(O_LWD, 2'd0, 2'd1, 8'h00)); emit(fR(F_ADD, 2'd1, 2'd1, 2'd2));
            emit(fI(O_SWD, 2'd0, 2'd2, 8'h05)); emit(fI(O_LWD, 2'd0, 2'd3, 8'h05)); emit_wwd(3);
            emit(fI(O_SWD, 2'd0, 2'd3, 8'h06)); emit(fI(O_SWD, 2'd0, 2'd1, 8'h06)); emit(fI(O_LWD, 2'd0, 2'd2, 8'h06)); emit_wwd(2);
            emit(fI(O_LHI, 2'd0, 2'd1, 8'h00));       // r1 = 0
            emit(fI(O_LWD, 2'd1, 2'd2, 8'h05)); emit_wwd(2);   // program words as data
            emit(fI(O_LWD, 2'd1, 2'd3, 8'h06)); emit_wwd(3);
            emit(fI(O_BNE, 2'd2, 2'd3, 8'h02)); emit_wwd(2); emit_wwd(3);
            emit(fI(O_LHI, 2'd0, 2'd0, 8'h80));       // restore base r0 = 0x8040
            emit(fI(O_ADI, 2'd0, 2'd0, 8'h40));
            emit(fJ(O_JMP, 12'h100));
        end
    endtask

    integer i, n, rc, off, low;
    integer tr, limit;
    initial begin
        pw = 0;
        for (i = 0; i < SW; i = i + 1) image[i] = gen_inst(MODE == 1 ? 0 : KIND);
        pw = 0;
        if (MODE == 1) build_d1; else build_d2;
        #0.5;
        for (i = 0; i < SW; i = i + 1) begin
            env_r.mem[i] = image[i];
            env_d.mem[i] = image[i];
        end

        reset_n = 1;
        #2.75 reset_n = 0;
        #1 chk = 1;
        repeat (3) @(posedge clk);
        #2.25 reset_n = 1;

        if (MODE == 1) begin
            for (rc = 0; rc < NRESET; rc = rc + 1) begin
                n = 120 + mrnd(500);
                repeat (n) @(posedge clk);
                case (mrnd(6))
                    0: begin off = 1; low = 2;  end   // glitch inside a cycle
                    1: begin off = 2; low = 3;  end
                    2: begin off = 4; low = 4;  end   // across the negedge
                    3: begin off = 8; low = 12; end   // across one posedge
                    4: begin off = 3; low = 27; end   // across two/three posedges
                    default: begin off = 6; low = 7; end
                endcase
                @(posedge clk); #off; #0.25;
                reset_n = 0;
                #low;
                reset_n = 1;
            end
            repeat (NCYC) @(posedge clk);
        end else begin
            wait (env_r.ev_n >= NEV);
            tr = $time;
            limit = 4 * tr + 5000;
            while (cmp_i < NEV && $time < limit) #100;
            if (cmp_i < NEV) begin
                errors = errors + 1;
                $display("MISMATCH case%0d: DUT produced only %0d of %0d expected events (stalled or far too slow)", ID, env_d.ev_n, NEV);
            end
        end
        done = 1;
    end
endmodule

module tb;
    // MODE 1: lock-step, cycle exact
    tb_cpu_case #(.MODE(1), .LAT_R(0), .NRESET(26), .NCYC(4000), .SEED(32'h0BADF00D), .ID(0)) c0 ();
    tb_cpu_case #(.MODE(1), .LAT_R(1), .NRESET(18), .NCYC(4000), .SEED(32'h13572468), .ID(1)) c1 ();
    tb_cpu_case #(.MODE(1), .LAT_R(3), .NRESET(10), .NCYC(4000), .SEED(32'hCAFE1234), .ID(2)) c2 ();
    tb_cpu_case #(.MODE(1), .LAT_R(2), .NRESET(0),  .NCYC(6000), .SEED(32'h77665544), .ID(3)) c3 ();
    // MODE 2: memory instructions, transaction level
    tb_cpu_case #(.MODE(2), .LAT_R(0), .LAT_W(1), .KIND(1), .NEV(1500), .SEED(32'h1A2B3C4D), .ID(4)) c4 ();
    tb_cpu_case #(.MODE(2), .LAT_R(2), .LAT_W(3), .KIND(1), .NEV(1500), .SEED(32'h5E6F7081), .ID(5)) c5 ();
    tb_cpu_case #(.MODE(2), .LAT_R(0), .LAT_W(2), .KIND(2), .NEV(1500), .SEED(32'h99AABBCC), .ID(6)) c6 ();
    tb_cpu_case #(.MODE(2), .LAT_R(1), .LAT_W(1), .KIND(2), .NEV(1500), .SEED(32'h0DDBA11A), .ID(7)) c7 ();

    wire all_done = c0.done & c1.done & c2.done & c3.done & c4.done & c5.done & c6.done & c7.done;
    initial begin
        wait (all_done);
        #50;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples",
                   c0.errors + c1.errors + c2.errors + c3.errors + c4.errors + c5.errors + c6.errors + c7.errors,
                   c0.samples + c1.samples + c2.samples + c3.samples + c4.samples + c5.samples + c6.samples + c7.samples);

    initial begin
        #40000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
