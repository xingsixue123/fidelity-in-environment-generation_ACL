`timescale 1ns/1ps
// Testbench for the PC register (all logic on posedge clk; rst is treated as synchronous: ce changes only at a clock edge).
// Masked: pc in the single cycle after an edge that sampled rst=1 while ce was still 1. The prompt says pc is cleared at the
// edge *after* ce becomes 0, but a design may also clear pc immediately at the edge that samples rst; both end in pc=0 one edge later.
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst = 1'b1;
    reg  [5:0]  stall = 6'd0;
    reg         flush = 1'b0;
    reg  [31:0] new_pc = 32'd0;
    reg         branch_flag_i = 1'b0;
    reg  [31:0] branch_target_address_i = 32'd0;
    wire [31:0] pc_r, pc_d;
    wire        ce_r, ce_d;

    RefModule ref_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i),
                     .branch_target_address_i(branch_target_address_i), .pc(pc_r), .ce(ce_r));
    TopModule dut_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i),
                     .branch_target_address_i(branch_target_address_i), .pc(pc_d), .ce(ce_d));

    integer errors  = 0;
    integer samples = 0;
    integer edges   = 0;
    reg     mask_pc = 1'b0;
    always @(posedge clk) begin
        edges   <= edges + 1;
        mask_pc <= (rst === 1'b1) && (ce_r !== 1'b0);
    end

    task automatic check;
        begin
            if (edges >= 2) begin
                samples = samples + 1;
                if (ce_r !== ce_d || (!mask_pc && pc_r !== pc_d)) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b stall=%b flush=%b br=%b | ref pc=%h ce=%b | dut pc=%h ce=%b (mask_pc=%b)",
                                 $time, rst, stall, flush, branch_flag_i, pc_r, ce_r, pc_d, ce_d, mask_pc);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'hA54FF53A;
    function automatic [31:0] rnd();
        begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic drive(input r, input [5:0] st, input fl, input [31:0] npc, input bf, input [31:0] bt);
        begin
            @(posedge clk); #3;
            rst = r; stall = st; flush = fl; new_pc = npc; branch_flag_i = bf; branch_target_address_i = bt;
        end
    endtask

    integer i, j;
    reg [31:0] x, y, z;
    initial begin
        // reset phase: random control inputs while ce=0 (pc must stay 0)
        drive(1, 6'd0, 0, 32'h11111111, 0, 32'h22222222);
        drive(1, 6'd1, 1, 32'h33333333, 1, 32'h44444444);
        drive(1, 6'd0, 1, 32'h55555555, 0, 32'h66666666);
        drive(1, 6'd0, 0, 32'h0, 1, 32'h77777777);
        // release: first edge sets ce, pc stays 0 (ce was 0), then counting by 4
        drive(0, 6'd0, 1, 32'h88888888, 1, 32'h99999999);   // flush asserted in the first cycle after the release edge setup
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        for (i = 0; i < 12; i = i + 1) drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        // stall[0] holds pc; other stall bits are ignored
        for (i = 0; i < 4; i = i + 1) drive(0, 6'b000001, 0, 32'h0, 0, 32'h0);
        for (i = 0; i < 4; i = i + 1) drive(0, 6'b111110, 0, 32'h0, 0, 32'h0);
        for (i = 0; i < 3; i = i + 1) drive(0, 6'b111111, 0, 32'h0, 0, 32'h0);
        drive(0, 6'b000000, 0, 32'h0, 0, 32'h0);
        drive(0, 6'b000000, 0, 32'h0, 0, 32'h0);
        // branch taken, branch while stalled (not taken), branch with other stall bits set
        drive(0, 6'd0, 0, 32'h0, 1, 32'h00001000);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd1, 0, 32'h0, 1, 32'h00002000);
        drive(0, 6'd1, 0, 32'h0, 1, 32'h00002000);
        drive(0, 6'b100000, 0, 32'h0, 1, 32'h00003000);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        // flush: with and without stall, flush wins over branch
        drive(0, 6'd0, 1, 32'h00004000, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd1, 1, 32'h00005000, 0, 32'h0);
        drive(0, 6'd1, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 1, 32'h00006000, 1, 32'h0000AAAA);
        drive(0, 6'd1, 1, 32'h00007000, 1, 32'h0000BBBB);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        // flush with new_pc == 0 and target == pc values, unaligned values, wrap-around
        drive(0, 6'd0, 1, 32'hFFFFFFF8, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 1, 32'h00000003, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 1, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 1, 32'hFFFFFFFF);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        // single-edge reset, then multi-edge resets with the control inputs active during them
        for (j = 1; j <= 4; j = j + 1) begin
            for (i = 0; i < 5; i = i + 1) drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
            for (i = 0; i < j; i = i + 1) drive(1, 6'd0, (i == 1), 32'h12345678, (i == 2), 32'h87654321);
            for (i = 0; i < 6; i = i + 1) drive(0, 6'd0, (i == 3), 32'h00000100, (i == 4), 32'h00000200);
        end
        // reset asserted in the middle of a cycle (held across the next edge): ce/pc may only change at the edge
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(1, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        for (i = 0; i < 6; i = i + 1) drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        // reset pulses that contain no clock edge (+3 .. +4): must be completely ignored
        for (i = 0; i < 5; i = i + 1) begin
            drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
            rst = 1'b1; #1; rst = 1'b0;
            drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
            drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        end
        // flush right in the cycle in which ce is still 0 after a reset
        drive(1, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(1, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 1, 32'hDEADBEE0, 0, 32'h0);
        drive(0, 6'd0, 1, 32'hDEADBEE0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        // constrained random
        for (i = 0; i < 6000; i = i + 1) begin
            x = rnd(); y = rnd(); z = rnd();
            drive((x[7:0] < 8'd5), (x[9:8] == 2'd0) ? {y[5:1], 1'b1} : {y[5:1], 1'b0}, (x[12:10] == 3'd0), y,
                  (x[15:13] < 3'd3), z);
        end
        // random with frequent resets
        for (i = 0; i < 1500; i = i + 1) begin
            x = rnd(); y = rnd(); z = rnd();
            drive((x[3:0] < 4'd4), y[5:0], (x[6:4] == 3'd0), z, x[8], rnd());
        end
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        drive(0, 6'd0, 0, 32'h0, 0, 32'h0);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
