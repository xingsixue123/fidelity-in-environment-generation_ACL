`timescale 1ns/1ps
// Testbench for PC_REG.
// Inputs change only at the falling clock edge (plus short glitch pulses mid-cycle that never span a
// rising edge). Outputs of RefModule and TopModule are compared at several points of every cycle:
//   +2 / +8  after the rising edge (before inputs change)  : registered behaviour, latency
//   +11      right after the inputs changed                : no combinational path from inputs
//   +14      in the middle of an input glitch              : only clock edges may change outputs
//   +17 / +19 after the glitch, just before the next edge  : outputs unchanged until the edge
// pc is not compared in the single cycle after a rising edge that samples rst=1 while ce was 1
// (the prompt does not say whether pc is cleared on that very edge or one edge later).
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;          // period 20, rising edges at 10, 30, ...

    reg         rst = 1'b1;
    reg  [5:0]  stall = 6'd0;
    reg         flush = 1'b0;
    reg  [31:0] new_pc = 32'd0;
    reg         branch_flag_i = 1'b0;
    reg  [31:0] branch_target_address_i = 32'd0;

    wire [31:0] pc_ref, pc_dut;
    wire        ce_ref, ce_dut;

    RefModule good1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref), .ce(ce_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut), .ce(ce_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     started = 1'b0;     // set at the first rising edge
    reg     pc_known = 1'b0;    // pc defined by the prompt in the current cycle

    task cmp;
        reg bad;
        begin
            if (started && ce_ref !== 1'bx) begin
                samples = samples + 1;
                bad = 1'b0;
                if (ce_dut !== ce_ref) bad = 1'b1;
                if (pc_known && (pc_dut !== pc_ref)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b stall=%b flush=%b br=%b ce(dut/ref)=%b/%b pc(dut/ref)=%h/%h known=%b",
                                 $time, rst, stall, flush, branch_flag_i, ce_dut, ce_ref, pc_dut, pc_ref, pc_known);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        // ce_ref still holds its pre-edge value here (NBA update happens later)
        if (ce_ref === 1'b0)      pc_known = 1'b1;
        else if (rst === 1'b1)    pc_known = 1'b0;
        started = 1'b1;
        #2  cmp;
        #6  cmp;     // +8
        #3  cmp;     // +11
        #3  cmp;     // +14
        #3  cmp;     // +17
        #2  cmp;     // +19
    end

    // ------------------------------------------------------------------ stimulus
    integer seed = 32'h0C0FFEE5;
    integer glitch_sel;     // 0 none, 1 rst, 2 flush, 3 branch, 4 stall0
    integer i;

    function [31:0] rnd_addr;
        input integer dummy;
        integer k;
        begin
            k = $random(seed) & 15;
            case (k)
                0: rnd_addr = 32'd0;
                1: rnd_addr = 32'hFFFFFFFC;
                2: rnd_addr = 32'hFFFFFFFD;
                3: rnd_addr = 32'hFFFFFFFF;
                4: rnd_addr = 32'h00000001;
                5: rnd_addr = 32'h7FFFFFFC;
                6: rnd_addr = 32'h80000000;
                7: rnd_addr = {$random(seed)} & 32'h000000FF;
                8: rnd_addr = {$random(seed)} & 32'hFFFFFFFC;
                default: rnd_addr = $random(seed);
            endcase
        end
    endfunction

    // drive one cycle: inputs are applied at the falling edge and optionally glitched mid-cycle
    task cyc;
        input         r;
        input  [5:0]  st;
        input         fl;
        input  [31:0] npc;
        input         br;
        input  [31:0] tgt;
        input integer gl;
        begin
            rst = r; stall = st; flush = fl; new_pc = npc; branch_flag_i = br; branch_target_address_i = tgt;
            // inputs now stable for the coming rising edge; glitch (if any) at +12..+15 of the previous period
            if (gl != 0) begin
                #2;
                case (gl)
                    1: rst = ~rst;
                    2: flush = ~flush;
                    3: branch_flag_i = ~branch_flag_i;
                    4: stall = ~stall;
                    5: begin rst = ~rst; flush = ~flush; branch_flag_i = ~branch_flag_i; stall = ~stall; end
                endcase
                #3;
                rst = r; stall = st; flush = fl; branch_flag_i = br;
                @(negedge clk);
            end else begin
                @(negedge clk);
            end
        end
    endtask

    // plain cycle shortcuts
    task idle_cyc;  begin cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0); end endtask

    reg [31:0] a, b;
    integer n, k, burst;
    initial begin
        @(negedge clk);                 // first falling edge at t=20
        // ---- power-up reset: garbage on the other inputs; ce must be 0 and pc 0
        cyc(1'b1, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        cyc(1'b1, 6'b111111, 1'b1, 32'h12345678, 1'b1, 32'h9ABCDEF0, 0);
        cyc(1'b1, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h40, 0);
        // ---- release reset: first edge ce=0 -> pc stays 0 (even with flush/branch requested), then +4
        cyc(1'b0, 6'd0, 1'b1, 32'h55555554, 1'b1, 32'hAAAAAAA8, 0);   // ce=0 at this edge: pc <- 0 although flush
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0);                 // pc: 0 -> 4
        for (i = 0; i < 6; i = i + 1) idle_cyc;
        // ---- stall[0] holds; other stall bits irrelevant
        cyc(1'b0, 6'b000001, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        cyc(1'b0, 6'b000001, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        cyc(1'b0, 6'b111110, 1'b0, 32'd0, 1'b0, 32'd0, 0);            // stall[0]=0: advance
        cyc(1'b0, 6'b011111, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        cyc(1'b0, 6'b100000, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        // ---- branch
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b1, 32'h00001000, 0);
        idle_cyc; idle_cyc;
        cyc(1'b0, 6'd1, 1'b0, 32'd0, 1'b1, 32'h00002000, 0);          // branch in a stall cycle: not taken
        cyc(1'b0, 6'd1, 1'b0, 32'd0, 1'b1, 32'h00003000, 0);
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b1, 32'h00004003, 0);          // unaligned target
        idle_cyc; idle_cyc;
        // ---- flush
        cyc(1'b0, 6'd0, 1'b1, 32'h00000100, 1'b0, 32'd0, 0);
        idle_cyc;
        cyc(1'b0, 6'd1, 1'b1, 32'h00000200, 1'b0, 32'd0, 0);          // flush wins over stall[0]
        cyc(1'b0, 6'd1, 1'b0, 32'h00000300, 1'b0, 32'd0, 0);          // stall holds
        cyc(1'b0, 6'd0, 1'b1, 32'h00000400, 1'b1, 32'h00000500, 0);   // flush and branch together
        cyc(1'b0, 6'd1, 1'b1, 32'h00000600, 1'b1, 32'h00000700, 0);   // flush, branch, stall
        idle_cyc;
        // ---- wrap around
        cyc(1'b0, 6'd0, 1'b1, 32'hFFFFFFFC, 1'b0, 32'd0, 0);
        idle_cyc; idle_cyc;
        cyc(1'b0, 6'd0, 1'b1, 32'hFFFFFFFF, 1'b0, 32'd0, 0);
        idle_cyc;
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b1, 32'hFFFFFFFE, 0);
        idle_cyc; idle_cyc;
        cyc(1'b0, 6'd0, 1'b1, 32'h7FFFFFFC, 1'b0, 32'd0, 0);
        idle_cyc;
        // ---- single-cycle reset in the middle of operation (ce 1 -> 0 -> 1)
        cyc(1'b1, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        cyc(1'b0, 6'd0, 1'b1, 32'h00000800, 1'b0, 32'd0, 0);          // ce=0: pc <- 0 despite flush
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        idle_cyc; idle_cyc;
        cyc(1'b1, 6'd1, 1'b0, 32'd0, 1'b0, 32'd0, 0);                 // reset together with stall
        cyc(1'b0, 6'd1, 1'b0, 32'd0, 1'b0, 32'd0, 0);                 // ce=0 with stall[0]=1: pc still cleared
        cyc(1'b0, 6'd1, 1'b0, 32'd0, 1'b1, 32'h00000900, 0);          // ce=1 now, stall: hold at 0
        idle_cyc; idle_cyc;
        // two-cycle reset and branch right at the release
        cyc(1'b1, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        cyc(1'b1, 6'd0, 1'b1, 32'h00000A00, 1'b1, 32'h00000B00, 0);
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b1, 32'h00000C00, 0);          // ce=0: pc <- 0
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b1, 32'h00000D00, 0);          // ce=1: branch taken
        idle_cyc;
        // reset asserted for one cycle exactly when flush is active
        cyc(1'b1, 6'd0, 1'b1, 32'h00000E00, 1'b0, 32'd0, 0);
        cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, 0);
        idle_cyc;
        // ---- glitches of every kind in directed form (never spanning a rising edge)
        for (i = 1; i <= 5; i = i + 1) begin
            cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, i);
            cyc(1'b0, 6'd1, 1'b0, 32'd0, 1'b0, 32'd0, i);
            cyc(1'b0, 6'd0, 1'b1, 32'h00000F00, 1'b1, 32'h00001100, i);
            cyc(1'b1, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, i);
            cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, i);
            cyc(1'b0, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0, i);
        end
        // ---- random phase
        burst = 0;
        for (n = 0; n < 12000; n = n + 1) begin
            k = $random(seed) & 255;
            a = rnd_addr(0);
            b = rnd_addr(0);
            if (burst > 0) begin
                burst = burst - 1;
                glitch_sel = ((($random(seed) & 7) == 0) ? (1 + (($random(seed) & 7) % 5)) : 0);
                cyc(1'b1, $random(seed), $random(seed), a, $random(seed), b, glitch_sel);
            end else begin
                glitch_sel = ((($random(seed) & 7) == 0) ? (1 + (($random(seed) & 7) % 5)) : 0);
                if (k < 6) begin
                    burst = $random(seed) & 3;
                    cyc(1'b1, $random(seed), $random(seed), a, $random(seed), b, glitch_sel);
                end else begin
                    cyc(1'b0,
                        (($random(seed) & 3) == 0) ? ($random(seed) | 6'd1) : (($random(seed) & 1) ? ($random(seed) & 6'b111110) : $random(seed)),
                        (($random(seed) & 7) == 0), a,
                        (($random(seed) & 3) == 0), b, glitch_sel);
                end
            end
        end
        idle_cyc; idle_cyc;
        #5;
        $finish;
    end

    final begin
        $display("Hint: errors=%0d", errors);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
