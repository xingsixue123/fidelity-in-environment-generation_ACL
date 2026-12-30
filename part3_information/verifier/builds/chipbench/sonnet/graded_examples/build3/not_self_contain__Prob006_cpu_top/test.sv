`timescale 1ns/1ps
// =====================================================================================
// Testbench for the simplified 16-bit multi-cycle CPU (TopModule).
//  * Program/data memory is external: every CPU model (the DUT and four reference variants)
//    gets its own behavioural memory (Tb_Mem) on its own inout `data` bus.  The memory is driven
//    only by that model's readM / address / data; it answers with `inputReady` + data after a
//    request-dependent latency (identical pseudo-random sequence for every instance).
//      read  : readM=1 -> after `lat` wait cycles drives data=mem[address], inputReady=1 (1 cycle);
//              while waiting the bus carries garbage (CPU must wait for inputReady).
//      write : readM=0 and the CPU drives `data` -> after `lat` wait cycles mem[address]=data,
//              inputReady=1.
//  * The reference exists in four variants (optional extra write-back cycle after the memory
//    access of LWD and/or SWD: allowed by the prompt's stage list, not pinned by it).  The DUT
//    must match (cycle exactly, every output, every check) at least one variant for the whole
//    run; the reported mismatch count is the minimum over the variants.
//  * Compared each cycle at posedge+1, +3, +7.5, +9: readM, address, num_inst, output_port
//    (including Z), the resolved data bus and the (count,address,data) of the last memory write.
//    Reference X = don't care.
//  * Stimulus is only clock/reset_n/latency mode (all time scripted): reset asserted/released at
//    several clock phases, sub-cycle reset glitches (no clock edge), reset in every phase of
//    instruction execution (sweeps), directed programs (ALU corners, immediates, branches, jumps,
//    memory, ENI/DSI/HLT) and constrained-random programs, under several memory latency modes.
// =====================================================================================

module Tb_Mem (
    input             clk,
    input             reset_n,
    input             readM,
    input      [15:0] address,
    inout      [15:0] data,
    input      [2:0]  lat_mode,
    output reg        inputReady,
    output reg [15:0] wcnt,
    output reg [15:0] waddr,
    output reg [15:0] wdata
);
    reg [15:0] arr [0:65535];
    reg        oe;
    reg [15:0] odata;
    reg        active;
    integer    cnt, lat;
    reg [31:0] lf;

    assign data = oe ? odata : 16'bz;

    initial begin
        inputReady = 1'b0; oe = 1'b0; odata = 16'd0; active = 1'b0; cnt = 0; lat = 0;
        lf = 32'h2545F491; wcnt = 16'd0; waddr = 16'd0; wdata = 16'd0;
    end

    task poke(input [15:0] a, input [15:0] v);
        begin arr[a] = v; end
    endtask

    function [15:0] word(input [15:0] a);
        reg [15:0] h;
        begin
            if (^a === 1'bx) word = 16'hxxxx;
            else if (^arr[a] !== 1'bx) word = arr[a];
            else begin
                h = a * 16'h9E37 + 16'h79B9;
                word = h ^ (h >> 5) ^ {a[3:0], a[15:4]};
            end
        end
    endfunction

    function integer pick(input [2:0] mode, input [31:0] r);
        begin
            case (mode)
                3'd0: pick = 0;
                3'd1: pick = 1;
                3'd2: pick = (r[7:0] < 8'd128) ? 0 : (r[7:0] < 8'd192) ? 1 : (r[7:0] < 8'd240) ? 2 : 3;
                3'd3: pick = 2;
                default: pick = r[10:8];
            endcase
        end
    endfunction

    task do_req(input wr);
        begin
            if (!active) begin
                active = 1'b1; cnt = 0;
                lf = lf ^ (lf << 13); lf = lf ^ (lf >> 17); lf = lf ^ (lf << 5);
                lat = pick(lat_mode, lf);
            end
            if (cnt >= lat) begin
                if (wr) begin
                    arr[address] = data;
                    wcnt = wcnt + 16'd1; waddr = address; wdata = data;
                end else begin
                    oe = 1'b1; odata = word(address);
                end
                inputReady = 1'b1;
                active = 1'b0;
            end else begin
                cnt = cnt + 1;
                if (!wr) begin oe = 1'b1; odata = ~word(address); end
            end
        end
    endtask

    always @(posedge clk) begin
        #0.5; oe = 1'b0; inputReady = 1'b0;
        #3.5;
        if (reset_n === 1'b1) begin
            if (readM === 1'b1) do_req(1'b0);
            else if (readM === 1'b0 && data !== 16'hzzzz) do_req(1'b1);
            else active = 1'b0;
        end else active = 1'b0;
    end

    always @(negedge reset_n) begin
        oe = 1'b0; inputReady = 1'b0; active = 1'b0;
    end
endmodule

module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       reset_n = 1'b0;
    reg [2:0] lat_mode = 3'd0;

    // ------------------------------ DUT + its memory ------------------------------
    wire        rm_d, ir_d;
    wire [15:0] ad_d, ni_d, op_d, wc_d, wa_d, wd_d;
    tri  [15:0] bus_d;

    TopModule u_dut (.readM(rm_d), .address(ad_d), .data(bus_d), .inputReady(ir_d),
                     .reset_n(reset_n), .clk(clk), .num_inst(ni_d), .output_port(op_d));
    Tb_Mem m_dut (.clk(clk), .reset_n(reset_n), .readM(rm_d), .address(ad_d), .data(bus_d),
                  .lat_mode(lat_mode), .inputReady(ir_d), .wcnt(wc_d), .waddr(wa_d), .wdata(wd_d));

    // ------------------------------ reference variants ------------------------------
    genvar g;
    generate
        for (g = 0; g < 4; g = g + 1) begin : gv
            wire        rm, ir;
            wire [15:0] ad, ni, op, wc, wa, wd;
            tri  [15:0] bus;
            RefModule #(.LWD_X(g & 1), .SWD_X((g >> 1) & 1)) u (
                .readM(rm), .address(ad), .data(bus), .inputReady(ir),
                .reset_n(reset_n), .clk(clk), .num_inst(ni), .output_port(op));
            Tb_Mem m (.clk(clk), .reset_n(reset_n), .readM(rm), .address(ad), .data(bus),
                      .lat_mode(lat_mode), .inputReady(ir), .wcnt(wc), .waddr(wa), .wdata(wd));
        end
    endgenerate

    // ------------------------------ comparison ------------------------------
    integer errv [0:3];
    integer samples = 0;
    integer shown = 0;

    // A reference field that is entirely X is "don't care"; otherwise it must match exactly (0/1/Z).
    // (The reference only ever drives whole fields to X, never single bits.)
    function automatic bit fld(input [15:0] r, input [15:0] d);
        fld = (r === 16'hxxxx) || (r === d);
    endfunction
    function automatic bit same(input [112:0] r, input [112:0] d);
        same = (r[112] === 1'bx || r[112] === d[112]) &&
               fld(r[111:96], d[111:96]) && fld(r[95:80], d[95:80]) && fld(r[79:64], d[79:64]) &&
               fld(r[63:48], d[63:48])   && fld(r[47:32], d[47:32]) && fld(r[31:16], d[31:16]) &&
               fld(r[15:0], d[15:0]);
    endfunction

    function automatic [112:0] getr(input integer k);
        case (k)
            0: getr = {gv[0].rm, gv[0].ad, gv[0].ni, gv[0].op, gv[0].bus, gv[0].wc, gv[0].wa, gv[0].wd};
            1: getr = {gv[1].rm, gv[1].ad, gv[1].ni, gv[1].op, gv[1].bus, gv[1].wc, gv[1].wa, gv[1].wd};
            2: getr = {gv[2].rm, gv[2].ad, gv[2].ni, gv[2].op, gv[2].bus, gv[2].wc, gv[2].wa, gv[2].wd};
            default: getr = {gv[3].rm, gv[3].ad, gv[3].ni, gv[3].op, gv[3].bus, gv[3].wc, gv[3].wa, gv[3].wd};
        endcase
    endfunction

    task automatic chk;
        integer k;
        reg [112:0] rv, vec_d;
        begin
            samples = samples + 1;
            vec_d = {rm_d, ad_d, ni_d, op_d, bus_d, wc_d, wa_d, wd_d};
            for (k = 0; k < 4; k = k + 1) if (errv[k] < 50) begin   // a variant with >= 50 mismatches is dead
                rv = getr(k);
                if (rv !== vec_d && !same(rv, vec_d)) begin
                    errv[k] = errv[k] + 1;
                    if (k == 0 && shown < 6) begin
                        shown = shown + 1;
                        $display("MISMATCH(v0) t=%0t rst_n=%b ref{rM=%b ad=%h ni=%h op=%h bus=%h wc=%h wa=%h wd=%h} dut{rM=%b ad=%h ni=%h op=%h bus=%h wc=%h wa=%h wd=%h}",
                                 $time, reset_n,
                                 rv[112], rv[111:96], rv[95:80], rv[79:64], rv[63:48], rv[47:32], rv[31:16], rv[15:0],
                                 vec_d[112], vec_d[111:96], vec_d[95:80], vec_d[79:64], vec_d[63:48], vec_d[47:32], vec_d[31:16], vec_d[15:0]);
                    end
                end
            end
        end
    endtask

    // every variant already failed -> verdict is FAIL whatever follows: stop early (keeps failing runs fast)
    always @(posedge clk) if (samples > 0 && errv[0] >= 50 && errv[1] >= 50 && errv[2] >= 50 && errv[3] >= 50) begin
        #1 $finish;
    end

    always @(posedge clk) begin
        #1   chk;
        #2   chk;
        #4.5 chk;
        #1.5 chk;
    end

    // ------------------------------ memory loading ------------------------------
    task automatic pk(input [15:0] a, input [15:0] v);
        begin
            m_dut.poke(a, v);
            gv[0].m.poke(a, v);
            gv[1].m.poke(a, v);
            gv[2].m.poke(a, v);
            gv[3].m.poke(a, v);
        end
    endtask

    // ------------------------------ assembler ------------------------------
    localparam [1:0] r0 = 2'd0, r1 = 2'd1, r2 = 2'd2, r3 = 2'd3;

    function [15:0] fR(input [5:0] f, input [1:0] s, input [1:0] t, input [1:0] d);
        fR = {4'hF, s, t, d, f};
    endfunction
    function [15:0] fI(input [3:0] o, input [1:0] s, input [1:0] t, input [7:0] i);
        fI = {o, s, t, i};
    endfunction
    function [15:0] I_ADD(input [1:0] d, input [1:0] s, input [1:0] t); I_ADD = fR(6'd0, s, t, d); endfunction
    function [15:0] I_SUB(input [1:0] d, input [1:0] s, input [1:0] t); I_SUB = fR(6'd1, s, t, d); endfunction
    function [15:0] I_AND(input [1:0] d, input [1:0] s, input [1:0] t); I_AND = fR(6'd2, s, t, d); endfunction
    function [15:0] I_ORR(input [1:0] d, input [1:0] s, input [1:0] t); I_ORR = fR(6'd3, s, t, d); endfunction
    function [15:0] I_NOT(input [1:0] d, input [1:0] s, input [1:0] t); I_NOT = fR(6'd4, s, t, d); endfunction
    function [15:0] I_TCP(input [1:0] d, input [1:0] s, input [1:0] t); I_TCP = fR(6'd5, s, t, d); endfunction
    function [15:0] I_SHL(input [1:0] d, input [1:0] s, input [1:0] t); I_SHL = fR(6'd6, s, t, d); endfunction
    function [15:0] I_SHR(input [1:0] d, input [1:0] s, input [1:0] t); I_SHR = fR(6'd7, s, t, d); endfunction
    function [15:0] I_JPR(input [1:0] s, input [1:0] t, input [1:0] d); I_JPR = fR(6'd25, s, t, d); endfunction
    function [15:0] I_JRL(input [1:0] d, input [1:0] s, input [1:0] t); I_JRL = fR(6'd26, s, t, d); endfunction
    function [15:0] I_WWD(input [1:0] s, input [1:0] t, input [1:0] d); I_WWD = fR(6'd28, s, t, d); endfunction
    function [15:0] I_HLT(input [1:0] s, input [1:0] t, input [1:0] d); I_HLT = fR(6'd29, s, t, d); endfunction
    function [15:0] I_ENI(input [1:0] s, input [1:0] t, input [1:0] d); I_ENI = fR(6'd30, s, t, d); endfunction
    function [15:0] I_DSI(input [1:0] s, input [1:0] t, input [1:0] d); I_DSI = fR(6'd31, s, t, d); endfunction
    function [15:0] I_ADI(input [1:0] t, input [1:0] s, input [7:0] i); I_ADI = fI(4'd4, s, t, i); endfunction
    function [15:0] I_ORI(input [1:0] t, input [1:0] s, input [7:0] i); I_ORI = fI(4'd5, s, t, i); endfunction
    function [15:0] I_LHI(input [1:0] t, input [7:0] i);               I_LHI = fI(4'd6, 2'd0, t, i); endfunction
    function [15:0] I_LWD(input [1:0] t, input [1:0] s, input [7:0] i); I_LWD = fI(4'd7, s, t, i); endfunction
    function [15:0] I_SWD(input [1:0] t, input [1:0] s, input [7:0] i); I_SWD = fI(4'd8, s, t, i); endfunction
    function [15:0] I_BNE(input [1:0] s, input [1:0] t, input [7:0] i); I_BNE = fI(4'd0, s, t, i); endfunction
    function [15:0] I_BEQ(input [1:0] s, input [1:0] t, input [7:0] i); I_BEQ = fI(4'd1, s, t, i); endfunction
    function [15:0] I_BGZ(input [1:0] s, input [7:0] i);               I_BGZ = fI(4'd2, s, 2'd0, i); endfunction
    function [15:0] I_BLZ(input [1:0] s, input [7:0] i);               I_BLZ = fI(4'd3, s, 2'd0, i); endfunction
    function [15:0] I_JMP(input [11:0] a);                              I_JMP = {4'd9, a}; endfunction
    function [15:0] I_JAL(input [11:0] a);                              I_JAL = {4'd10, a}; endfunction

    integer cur;      // emit cursor
    integer dyn;      // rough dynamic instruction count of the loaded program
    task automatic emit(input [15:0] w);
        begin pk(cur[15:0], w); cur = cur + 1; end
    endtask
    // load 16-bit constant k into register t (2 instructions)
    task automatic ldc(input [1:0] t, input [15:0] k);
        begin emit(I_LHI(t, k[15:8] + k[7])); emit(I_ADI(t, t, k[7:0])); end
    endtask
    integer endpc;    // address of the terminating self loop
    integer has_end;  // program has a terminating self loop
    task automatic fin;   // terminate program with a self loop
        begin endpc = cur; has_end = 1; emit(I_JMP(cur[11:0])); end
    endtask

    function [15:0] cv(input integer i);
        case (i % 12)
            0: cv = 16'h0000;  1: cv = 16'h0001;  2: cv = 16'h7FFF;  3: cv = 16'h8000;
            4: cv = 16'hFFFF;  5: cv = 16'h00FF;  6: cv = 16'hFF00;  7: cv = 16'h1234;
            8: cv = 16'hA5C3;  9: cv = 16'h5A3C; 10: cv = 16'h8001; default: cv = 16'h7FFE;
        endcase
    endfunction

    // ---------------- program 0: ALU functions on corner values + immediates ----------------
    task automatic prog_alu;
        integer p, f, q;
        reg [1:0] s_, t_, d_;
        begin
            cur = 0;
            for (p = 0; p < 9; p = p + 1) begin
                ldc(r1, cv(p)); ldc(r2, cv(p * 5 + 3));
                for (f = 0; f < 8; f = f + 1) begin
                    case ((f + p) % 5)
                        0: begin s_ = r1; t_ = r2; d_ = r3; end
                        1: begin s_ = r2; t_ = r1; d_ = r0; end
                        2: begin s_ = r1; t_ = r2; d_ = r1; end   // rd == rs
                        3: begin s_ = r1; t_ = r2; d_ = r2; end   // rd == rt
                        default: begin s_ = r1; t_ = r1; d_ = r3; end
                    endcase
                    emit(fR(f[5:0], s_, t_, d_));
                    emit(I_WWD(d_, r0, r0));
                    if (d_ == r1 || d_ == r2) begin
                        ldc(r1, cv(p)); ldc(r2, cv(p * 5 + 3));
                    end
                end
                emit(I_WWD(r1, r2, r3)); emit(I_WWD(r2, r1, r0));
            end
            // immediates: ADI/ORI/LHI with corner immediates on corner register values
            for (p = 0; p < 6; p = p + 1) begin
                ldc(r1, cv(p * 7 + 2));
                for (q = 0; q < 6; q = q + 1) begin
                    case (q)
                        0: emit(I_ADI(r2, r1, 8'h00));
                        1: emit(I_ADI(r2, r1, 8'h7F));
                        2: emit(I_ADI(r2, r1, 8'h80));
                        3: emit(I_ORI(r2, r1, 8'h0F));
                        4: emit(I_ORI(r2, r1, 8'h80));
                        default: emit(I_ORI(r2, r1, 8'hFF));
                    endcase
                    emit(I_WWD(r2, r0, r0));
                end
                emit(I_LHI(r3, 8'h80)); emit(I_WWD(r3, r1, r1));
                emit(I_LHI(r0, 8'h7F)); emit(I_WWD(r0, r1, r1));
                emit(I_LHI(r2, 8'h00)); emit(I_WWD(r2, r1, r1));
                emit(I_LHI(r1, 8'hFF)); emit(I_WWD(r1, r1, r1));
                emit(I_ADI(r0, r0, 8'h01)); emit(I_ADI(r1, r0, 8'hFF)); emit(I_ADI(r3, r3, 8'h80));
                emit(I_WWD(r0, r1, r2)); emit(I_WWD(r1, r1, r2)); emit(I_WWD(r3, r1, r2));
            end
            fin;
            dyn = cur;
        end
    endtask

    // ---------------- program 1: branches ----------------
    task automatic prog_br;
        integer l0, l1, l2;
        begin
            cur = 0;
            emit(I_ADI(r1, r0, 8'd3));
            l0 = cur;
            emit(I_ADI(r3, r3, 8'd1));
            emit(I_ADI(r1, r1, 8'hFF));
            emit(I_BGZ(r1, l0 - cur));            // loops while r1 > 0
            emit(I_WWD(r3, r0, r0)); emit(I_WWD(r1, r0, r0));
            emit(I_BNE(r1, r3, 8'd3));            // taken: skip 2
            emit(I_ADI(r0, r0, 8'h11)); emit(I_ADI(r0, r0, 8'h22));
            emit(I_WWD(r0, r0, r0));
            emit(I_BEQ(r1, r3, 8'd3));            // not taken
            emit(I_ADI(r0, r0, 8'h05)); emit(I_WWD(r0, r0, r0));
            emit(I_BEQ(r1, r1, 8'd2));            // taken
            emit(I_ADI(r0, r0, 8'h40));
            emit(I_BEQ(r2, r1, 8'd1));            // taken, offset 1
            emit(I_BNE(r2, r1, 8'd1));            // not taken
            emit(I_BLZ(r3, 8'd4));                // r3>0: not taken
            emit(I_ADI(r0, r0, 8'h01));
            emit(I_BGZ(r2, 8'd4));                // r2==0: not taken
            emit(I_ADI(r0, r0, 8'h02));
            emit(I_BLZ(r2, 8'd4));                // r2==0: not taken
            emit(I_ADI(r0, r0, 8'h04));
            emit(I_BGZ(r3, 8'd3));                // taken
            emit(I_ADI(r0, r0, 8'h7F)); emit(I_ADI(r0, r0, 8'h7F));
            emit(I_WWD(r0, r0, r0));
            l1 = cur;                             // count up until r2 == r3 (BNE backwards)
            emit(I_ADI(r2, r2, 8'd1));
            emit(I_BNE(r2, r3, l1 - cur));
            emit(I_WWD(r2, r0, r0));
            // compare values differing in a single bit
            ldc(r1, 16'h8000); ldc(r2, 16'h0000);
            emit(I_BNE(r1, r2, 8'd3)); emit(I_ADI(r0, r0, 8'h10)); emit(I_ADI(r0, r0, 8'h20));
            emit(I_BEQ(r1, r2, 8'd2)); emit(I_ADI(r0, r0, 8'h08));
            ldc(r1, 16'h1235); ldc(r2, 16'h1234);
            emit(I_BNE(r1, r2, 8'd2)); emit(I_ADI(r0, r0, 8'h30));
            emit(I_BEQ(r1, r2, 8'd2)); emit(I_ADI(r0, r0, 8'h60));
            emit(I_WWD(r0, r0, r0));
            // BGZ / BLZ with non-negative values only
            ldc(r1, 16'h7FFF);
            emit(I_BGZ(r1, 8'd2)); emit(I_ADI(r0, r0, 8'h01));
            ldc(r1, 16'h0001);
            emit(I_BGZ(r1, 8'd2)); emit(I_ADI(r0, r0, 8'h02));
            ldc(r1, 16'h0000);
            emit(I_BGZ(r1, 8'd2)); emit(I_ADI(r0, r0, 8'h03));
            emit(I_BLZ(r1, 8'd2)); emit(I_ADI(r0, r0, 8'h04));
            ldc(r1, 16'h7FFF);
            emit(I_BLZ(r1, 8'd2)); emit(I_ADI(r0, r0, 8'h05));
            emit(I_WWD(r0, r0, r0));
            // countdown loop (BGZ backwards)
            ldc(r1, 16'd4); ldc(r2, 16'd0);
            l2 = cur;
            emit(I_ADD(r2, r2, r1));
            emit(I_ADI(r1, r1, 8'hFF));
            emit(I_BGZ(r1, l2 - cur));
            emit(I_WWD(r2, r0, r0));
            emit(I_JMP(12'h200));
            // far forward branch (+127) and far backward branch (-128)
            cur = 16'h0200;
            emit(I_ADI(r3, r3, 8'h07));
            emit(I_BEQ(r0, r0, 8'd127));          // -> 0x0280
            emit(I_ADI(r0, r0, 8'h55));           // skipped
            emit(I_WWD(r3, r0, r0));              // 0x0203: return point
            emit(I_JMP(12'h264));
            cur = 16'h0264;
            emit(I_WWD(r1, r0, r0));
            emit(I_JMP(12'h400));
            cur = 16'h0280;
            emit(I_WWD(r2, r0, r0));
            emit(I_JMP(12'h203));
            cur = 16'h0400;
            emit(I_ADI(r3, r3, 8'h07));
            emit(I_BEQ(r0, r0, 8'h80));           // -128 -> 0x0381
            emit(I_WWD(r3, r0, r0));              // 0x0402: return point
            emit(I_JMP(12'h500));
            cur = 16'h0381;
            emit(I_WWD(r3, r0, r0));
            emit(I_JMP(12'h402));
            cur = 16'h0500;
            fin;
            dyn = 260;
        end
    endtask

    // ---------------- program 2: jumps, links, PC high bits ----------------
    task automatic prog_jmp;
        begin
            cur = 0;
            emit(I_ADI(r1, r0, 8'h21)); emit(I_ADI(r2, r0, 8'h12));
            emit(I_JMP(12'h010));
            emit(I_ADI(r0, r0, 8'h77)); emit(I_WWD(r0, r0, r0));   // skipped
            cur = 16'h0010;
            emit(I_WWD(r0, r0, r0));
            emit(I_JAL(12'h020));                                  // r3 = 0x0012
            emit(I_WWD(r3, r0, r0));                               // 0x0012
            ldc(r1, 16'h0040);
            emit(I_JRL(r2, r1, r0));                               // r2 = PC+1, PC = r1
            emit(I_WWD(r2, r0, r0));
            ldc(r1, 16'h0050);
            emit(I_JRL(r1, r1, r3));                               // rd == rs
            emit(I_WWD(r1, r0, r0));
            ldc(r1, 16'h1000);
            emit(I_JPR(r1, r2, r3));                               // junk rt/rd fields, no register write
            emit(I_ADI(r0, r0, 8'h66));                            // skipped
            cur = 16'h0020;
            emit(I_WWD(r3, r0, r0));
            emit(I_JPR(r3, r1, r2));                               // back to 0x0012
            cur = 16'h0040;
            emit(I_WWD(r2, r0, r0)); emit(I_WWD(r1, r0, r0));
            emit(I_JPR(r2, r3, r0));
            cur = 16'h0050;
            emit(I_WWD(r1, r0, r0));
            emit(I_JPR(r1, r0, r0));
            // page 1
            cur = 16'h1000;
            emit(I_WWD(r1, r0, r0));
            emit(I_JAL(12'h005));                                  // r3 = 0x1002, PC = 0x1005
            emit(I_WWD(r3, r0, r0));                               // 0x1002
            emit(I_JMP(12'h010));                                  // -> 0x1010
            emit(I_ADI(r0, r0, 8'h11));
            emit(I_WWD(r3, r0, r0));                               // 0x1005
            emit(I_JPR(r3, r0, r0));
            cur = 16'h1010;
            ldc(r1, 16'h2FFF);
            emit(I_JPR(r1, r0, r0));
            // page 2 -> 3 by sequential increment
            cur = 16'h2FFF;
            emit(I_ADI(r0, r0, 8'h01));
            emit(I_WWD(r0, r0, r0));                               // 0x3000
            emit(I_JMP(12'h800));
            cur = 16'h3800;
            emit(I_WWD(r3, r0, r0));
            emit(I_JAL(12'h900));                                  // r3 = 0x3802
            emit(I_WWD(r3, r0, r0));
            ldc(r1, 16'h0FFE);
            emit(I_JPR(r1, r0, r0));
            cur = 16'h3900;
            emit(I_WWD(r3, r0, r0));
            emit(I_JPR(r3, r0, r0));
            // branches crossing 4K pages (16-bit PC arithmetic)
            cur = 16'h0FFE;
            emit(I_BEQ(r1, r1, 8'h22));                            // -> 0x1020
            emit(I_ADI(r0, r0, 8'h09));
            cur = 16'h1020;
            emit(I_WWD(r1, r0, r0));
            emit(I_ADI(r3, r3, 8'h01));
            emit(I_BEQ(r1, r1, 8'hD0));                            // 0x1022 - 0x30 -> 0x0FF2
            cur = 16'h0FF2;
            emit(I_WWD(r3, r0, r0));
            emit(I_JMP(12'h300));
            cur = 16'h0300;
            fin;
            dyn = 90;
        end
    endtask

    // ---------------- program 3: loads / stores ----------------
    task automatic prog_mem;
        begin
            cur = 0;
            emit(I_LHI(r1, 8'h40));                       // r1 = 0x4000
            emit(I_ADI(r2, r0, 8'h55));
            emit(I_SWD(r2, r1, 8'h00));
            emit(I_ADI(r2, r2, 8'h11)); emit(I_SWD(r2, r1, 8'h01));
            emit(I_ADI(r2, r2, 8'h11)); emit(I_SWD(r2, r1, 8'hFF));
            emit(I_ADI(r2, r2, 8'h11)); emit(I_SWD(r2, r1, 8'h7F));
            emit(I_ADI(r2, r2, 8'h11)); emit(I_SWD(r2, r1, 8'h80));
            emit(I_LWD(r3, r1, 8'h00)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r3, r1, 8'h01)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r0, r1, 8'hFF)); emit(I_WWD(r0, r0, r0));
            emit(I_LWD(r2, r1, 8'h7F)); emit(I_WWD(r2, r0, r0));
            emit(I_LWD(r3, r1, 8'h80)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r0, r1, 8'h05)); emit(I_WWD(r0, r0, r0));      // never written
            emit(I_ADD(r3, r0, r2));    emit(I_WWD(r3, r0, r0));      // load-to-use
            emit(I_SWD(r3, r1, 8'h02)); emit(I_LWD(r0, r1, 8'h02)); emit(I_WWD(r0, r0, r0));
            emit(I_SWD(r0, r1, 8'h03)); emit(I_SWD(r1, r1, 8'h04));  // each register as store data
            emit(I_SWD(r2, r1, 8'h05)); emit(I_SWD(r3, r1, 8'h06));
            emit(I_LWD(r3, r1, 8'h03)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r3, r1, 8'h04)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r3, r1, 8'h05)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r3, r1, 8'h06)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r1, r1, 8'h02)); emit(I_WWD(r1, r0, r0));      // base overwritten by load
            emit(I_LHI(r1, 8'h40));
            emit(I_SWD(r1, r1, 8'h00));                               // rs == rt
            emit(I_LWD(r2, r1, 8'h00)); emit(I_WWD(r2, r0, r0));
            ldc(r1, 16'hFFF0);
            emit(I_SWD(r0, r1, 8'h0F)); emit(I_SWD(r3, r1, 8'h0E));  // 0xFFFF, 0xFFFE
            emit(I_LWD(r2, r1, 8'h0F)); emit(I_WWD(r2, r0, r0));
            emit(I_LWD(r3, r1, 8'h0E)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r0, r1, 8'h10)); emit(I_WWD(r0, r0, r0));      // wraps to address 0 (code word)
            emit(I_LWD(r0, r1, 8'hE0)); emit(I_WWD(r0, r0, r0));
            emit(I_LHI(r1, 8'h41));
            emit(I_SWD(r0, r1, 8'h00)); emit(I_LWD(r2, r1, 8'h00));   // back to back
            emit(I_SWD(r2, r1, 8'h01)); emit(I_LWD(r3, r1, 8'h01)); emit(I_WWD(r3, r0, r0));
            ldc(r2, 16'hFFFF); emit(I_SWD(r2, r1, 8'h08));
            ldc(r2, 16'h0000); emit(I_SWD(r2, r1, 8'h09));
            emit(I_LWD(r3, r1, 8'h08)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r3, r1, 8'h09)); emit(I_WWD(r3, r0, r0));
            emit(I_LWD(r0, r1, 8'h08)); emit(I_LWD(r2, r1, 8'h09));  // consecutive loads
            emit(I_WWD(r0, r0, r0)); emit(I_WWD(r2, r0, r0));
            fin;
            dyn = cur + 20;
        end
    endtask

    // ---------------- program 4: ENI / DSI / HLT ----------------
    task automatic prog_misc;
        begin
            cur = 0;
            emit(I_ADI(r1, r0, 8'd5));
            emit(I_ENI(r1, r2, r3)); emit(I_WWD(r1, r0, r0));
            emit(I_DSI(r2, r3, r1)); emit(I_ADD(r2, r1, r1)); emit(I_WWD(r2, r0, r0));
            emit(I_ENI(r0, r0, r0)); emit(I_DSI(r3, r3, r3));
            emit(I_WWD(r1, r0, r0)); emit(I_WWD(r2, r0, r0)); emit(I_WWD(r3, r0, r0)); emit(I_WWD(r0, r0, r0));
            emit(I_LHI(r1, 8'h40)); emit(I_LWD(r2, r1, 8'h03)); emit(I_ENI(r2, r1, r0));
            emit(I_WWD(r2, r0, r0));
            emit(I_HLT(r1, r2, r3));
            emit(I_WWD(r2, r0, r0));                                  // must never execute
            emit(I_ADI(r0, r0, 8'h01));
            fin;
            dyn = 40;
        end
    endtask

    task automatic prog_hlt0;       // HLT as the very first instruction
        begin cur = 0; emit(I_HLT(r0, r0, r0)); emit(I_WWD(r0, r0, r0)); fin; dyn = 12; end
    endtask
    task automatic prog_hlt1;       // HLT right after a store
        begin
            cur = 0;
            emit(I_LHI(r1, 8'h40)); emit(I_ADI(r2, r0, 8'h66)); emit(I_SWD(r2, r1, 8'h01));
            emit(I_HLT(r0, r0, r0)); emit(I_LWD(r3, r1, 8'h01)); emit(I_WWD(r3, r0, r0)); fin;
            dyn = 20;
        end
    endtask

    // ---------------- program 5: short mixed program (reset sweeps) ----------------
    task automatic prog_mix;
        integer lp;
        begin
            cur = 0;
            emit(I_LHI(r1, 8'h40));
            emit(I_ADI(r2, r0, 8'h21));
            emit(I_SWD(r2, r1, 8'h03));
            emit(I_LWD(r3, r1, 8'h03));
            emit(I_WWD(r3, r0, r0));
            emit(I_ADD(r0, r3, r2));
            emit(I_WWD(r0, r0, r0));
            emit(I_JAL(12'h020));
            emit(I_WWD(r3, r0, r0));
            emit(I_LHI(r3, 8'h00)); emit(I_ADI(r3, r3, 8'h03));
            lp = cur;
            emit(I_SWD(r3, r1, 8'h00));
            emit(I_LWD(r2, r1, 8'h00));
            emit(I_ADD(r0, r0, r2));
            emit(I_ADI(r3, r3, 8'hFF));
            emit(I_BGZ(r3, lp - cur));
            emit(I_WWD(r0, r0, r0));
            emit(I_SHL(r2, r0, r1)); emit(I_SHR(r2, r2, r1)); emit(I_WWD(r2, r0, r0));
            emit(I_NOT(r2, r2, r0)); emit(I_TCP(r2, r2, r0)); emit(I_WWD(r2, r0, r0));
            emit(I_ENI(r0, r0, r0)); emit(I_DSI(r0, r0, r0));
            emit(I_BNE(r0, r2, 8'd2));
            emit(I_ADI(r0, r0, 8'h01));
            emit(I_WWD(r0, r0, r0));
            fin;
            cur = 16'h0020;
            emit(I_WWD(r3, r0, r0));
            emit(I_JPR(r3, r0, r0));
            dyn = 70;
        end
    endtask

    // ---------------- program 6: PC wrap-around at 0xFFFF (runs forever) ----------------
    task automatic prog_wrap;
        begin
            cur = 0;
            ldc(r1, 16'hFFFE);
            emit(I_JPR(r1, r0, r0));
            cur = 16'hFFFE;
            emit(I_ADI(r3, r3, 8'h01));
            emit(I_JAL(12'h00A));                         // at 0xFFFF: link = 0x0000, PC = 0xF00A
            cur = 16'hF00A;
            emit(I_WWD(r3, r0, r0));
            emit(I_JPR(r3, r0, r0));                      // back to 0x0000
            dyn = 40;
        end
    endtask

    // ---------------- constrained random program ----------------
    // r2 holds the data base 0x4000 and is never a destination; forward-only branches/jumps
    task automatic prog_rand(input integer n, input integer sd);
        integer i, t, k, sdl;
        reg [31:0] a, b;
        reg [1:0] s_, t_, d_;
        begin
            sdl = sd; cur = 0;
            emit(I_LHI(r2, 8'h40));
            a = $random(sdl); emit(I_ADI(r0, r0, a[7:0]));
            a = $random(sdl); emit(I_ADI(r1, r1, a[7:0]));
            a = $random(sdl); emit(I_ADI(r3, r3, a[7:0]));
            for (i = 0; i < n; i = i + 1) begin
                a = $random(sdl); b = $random(sdl);
                t  = a % 100;
                s_ = a[9:8]; t_ = a[11:10];
                d_ = (a[13:12] == 2'd0) ? r0 : (a[13:12] == 2'd1) ? r1 : r3;
                k  = 1 + (b[2:0] % 4);
                if (t < 28)       emit(fR({3'b000, b[10:8]} & 6'd7, s_, t_, d_));
                else if (t < 36)  emit(I_ADI(d_, s_, b[7:0]));
                else if (t < 42)  emit(I_ORI(d_, s_, b[7:0]));
                else if (t < 46)  emit(I_LHI(d_, b[7:0]));
                else if (t < 56)  emit(I_WWD(s_, t_, d_));
                else if (t < 64)  emit(I_LWD(d_, r2, b[7:0]));
                else if (t < 72)  emit(I_SWD(t_, r2, b[7:0]));
                else if (t < 78)  emit(I_BEQ(s_, t_, k[7:0]));
                else if (t < 84)  emit(I_BNE(s_, t_, k[7:0]));
                else if (t < 86)  emit(I_BGZ(r2, k[7:0]));
                else if (t < 88)  emit(I_BLZ(r2, k[7:0]));
                else if (t < 91)  emit(I_JMP((cur + (k % 3) + 1) & 12'hFFF));
                else if (t < 94)  emit(I_JAL((cur + (k % 3) + 1) & 12'hFFF));
                else if (t < 97)  emit(I_ENI(s_, t_, d_));
                else              emit(I_DSI(s_, t_, d_));
            end
            for (i = 0; i < 6; i = i + 1) emit(I_ENI(r0, r0, r0));
            emit(I_WWD(r0, r0, r0)); emit(I_WWD(r1, r0, r0)); emit(I_WWD(r3, r0, r0));
            fin;
            dyn = cur;
        end
    endtask

    // ---------------- scenario machinery ----------------
    integer dbg = 0;
    integer cpi [0:4];
    initial begin cpi[0] = 5; cpi[1] = 7; cpi[2] = 8; cpi[3] = 9; cpi[4] = 13; end

    task automatic ld(input integer pid);
        begin
            has_end = 0;
            case (pid)
                0: prog_alu;
                1: prog_br;
                2: prog_jmp;
                3: prog_mem;
                4: prog_misc;
                5: prog_hlt0;
                6: prog_hlt1;
                7: prog_mix;
                8: prog_wrap;
                default: prog_rand(40 + (pid % 5) * 12, 32'h1000 + pid * 7919);
            endcase
        end
    endtask

    // assert reset (async) at phase pha after an edge, load program, hold `hold` edges, release at
    // phase phb after the last held edge, then run long enough for the program to finish
    task automatic go(input integer pid, input integer mode, input real pha, input real phb,
                      input integer hold, input integer ncyc_override);
        integer n;
        begin
            if (dbg) $display("go pid=%0d mode=%0d t=%0t", pid, mode, $time);
            @(posedge clk); #(pha) reset_n = 1'b0;
            lat_mode = mode[2:0];
            ld(pid);
            repeat (hold) @(posedge clk);
            #(phb) reset_n = 1'b1;
            if (ncyc_override > 0) repeat (ncyc_override) @(posedge clk);
            else begin
                // run until the reference reaches the terminal self loop (or halts), then a few more cycles
                n = dyn * cpi[mode] + 40;
                while (n > 0 && !(has_end != 0 && gv[3].u.pc === endpc[15:0] && gv[3].u.state === 3'd0) && gv[3].u.state !== 3'd4) begin
                    @(posedge clk); n = n - 1;
                end
                repeat (14) @(posedge clk);
            end
        end
    endtask

    // reset pulse shorter than a clock period (no clock edge while reset is low)
    task automatic go_glitch(input integer pid, input integer mode, input real pha, input real width,
                             input integer ncyc);
        begin
            @(posedge clk); #(pha) reset_n = 1'b0;
            lat_mode = mode[2:0];
            ld(pid);
            #(width/2.0) chk;
            #(width/2.0) reset_n = 1'b1;
            repeat (ncyc) @(posedge clk);
        end
    endtask

    integer k, m, sdm, n0;
    reg [31:0] rv;
    real phs [0:3];
    real phr [0:3];

    initial begin
        for (k = 0; k < 4; k = k + 1) errv[k] = 0;
        phs[0] = 2.0; phs[1] = 6.0; phs[2] = 7.5; phs[3] = 9.5;
        phr[0] = 2.0; phr[1] = 4.5; phr[2] = 7.0; phr[3] = 9.5;
        reset_n = 1'b0; lat_mode = 3'd0;
        ld(0);
        repeat (3) @(posedge clk);
        #2 reset_n = 1'b1;
        n0 = dyn * cpi[0] + 40;
        while (n0 > 0 && !(gv[3].u.pc === endpc[15:0] && gv[3].u.state === 3'd0)) begin @(posedge clk); n0 = n0 - 1; end
        repeat (14) @(posedge clk);

        // directed programs, various memory latency modes, reset in the middle of the previous program
        go(1, 0, 2.0, 2.0, 2, 0);
        go(2, 0, 7.5, 2.0, 1, 0);
        go(3, 0, 2.0, 7.0, 3, 0);
        go(4, 0, 6.0, 2.0, 1, 0);
        go(5, 0, 2.0, 2.0, 2, 60);
        go(6, 3, 2.0, 2.0, 2, 0);
        go(0, 2, 9.5, 4.5, 2, 0);
        go(1, 2, 2.0, 2.0, 1, 0);
        go(2, 1, 2.0, 7.0, 1, 0);
        go(3, 1, 7.5, 2.0, 2, 0);
        go(3, 2, 2.0, 2.0, 1, 0);
        go(3, 3, 6.0, 9.5, 2, 0);
        go(3, 4, 2.0, 2.0, 1, 0);
        go(4, 3, 2.0, 7.0, 1, 0);
        go(4, 2, 2.0, 2.0, 1, 0);
        go(5, 4, 2.0, 2.0, 1, 40);
        go(6, 0, 2.0, 2.0, 1, 0);
        go(1, 4, 7.5, 2.0, 1, 0);
        go(2, 3, 2.0, 2.0, 1, 0);
        go(2, 4, 2.0, 4.5, 1, 0);
        go(1, 3, 2.0, 2.0, 1, 0);
        go(0, 4, 2.0, 2.0, 1, 0);
        go(0, 0, 2.0, 2.0, 1, 0);
        go(8, 0, 2.0, 2.0, 1, 0);
        go(8, 2, 6.0, 7.0, 2, 0);
        go(8, 4, 2.0, 2.0, 1, 0);

        // constrained-random programs
        for (k = 0; k < 14; k = k + 1)
            go(10 + k, k % 5, phs[k % 4], phr[(k / 2) % 4], 1 + (k % 3), 0);

        // reset sweeps: reset hits every phase of instruction execution of the mixed program
        for (k = 1; k <= 95; k = k + 1)
            go(7, k % 5, phs[k % 4], phr[(k / 4) % 4], 1 + (k % 2), k);
        for (k = 1; k <= 60; k = k + 1)
            go(4, (k + 2) % 5, phs[(k + 1) % 4], phr[k % 4], 1, k);
        for (k = 1; k <= 40; k = k + 1)
            go(3, k % 5, phs[k % 4], phr[(k / 3) % 4], 1, 3 * k);

        // sub-cycle reset glitches (no clock edge while reset_n is low)
        for (k = 2; k <= 60; k = k + 1)
            go_glitch(7, k % 5, (k % 3 == 0) ? 2.0 : (k % 3 == 1) ? 6.0 : 8.0, 0.6 + (k % 4) * 0.4, k);
        for (k = 2; k <= 40; k = k + 1)
            go_glitch(3, (k + 1) % 5, 2.0 + (k % 3), 1.0, 2 * k);

        // a few more random programs after all that
        for (k = 0; k < 6; k = k + 1)
            go(30 + k, (k * 3) % 5, phs[k % 4], phr[k % 4], 1, 0);

        repeat (3) @(posedge clk);
        $finish;
    end

    initial begin #2_000_000_000; $display("TIMEOUT"); $finish; end

    function integer minerr(input integer dummy);
        integer j, mn;
        begin
            mn = errv[0];
            for (j = 1; j < 4; j = j + 1) if (errv[j] < mn) mn = errv[j];
            minerr = mn;
        end
    endfunction

    final begin
        $display("per-variant mismatches: %0d %0d %0d %0d", errv[0], errv[1], errv[2], errv[3]);
        $display("Mismatches: %0d in %0d samples", minerr(0), samples);
    end
endmodule
