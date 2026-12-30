`timescale 1ns/1ps
// Testbench: PC register.
// Checked every cycle (sampled 10x per cycle): pc and ce, against a reference that follows the prompt:
//   ce <= !rst at each edge; if ce (before the edge) is 0 pc <= 0; else flush -> new_pc; else stall[0] -> hold;
//   else branch -> target; else pc+4.
// Not checked (prompt silent / ambiguous):
//   * pc in the one cycle right after an edge at which rst is first sampled high (a design may clear pc
//     immediately or one edge later; from the next edge on pc must be 0),
//   * rst is applied in sync with the clock; the compare is masked from the rst change until the next edge
//     (neutral to a sync or async reset),
//   * flush is never asserted while ce is 0 (flush-vs-ce priority is not specified).
module tb;
    reg         clk = 0;
    always #5 clk = ~clk;

    reg         rst, flush, branch_flag_i;
    reg  [5:0]  stall;
    reg  [31:0] new_pc, branch_target_address_i;
    wire [31:0] r_pc, d_pc;
    wire        r_ce, d_ce;

    RefModule ref_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i),
                     .branch_target_address_i(branch_target_address_i), .pc(r_pc), .ce(r_ce));
    TopModule dut_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i),
                     .branch_target_address_i(branch_target_address_i), .pc(d_pc), .ce(d_ce));

    integer errors = 0, samples = 0;
    reg chk = 0;        // enabled after reset has been applied
    reg mask = 0;       // masks everything (reset-timing neutrality)
    reg mask_pc = 0;    // masks pc only

    // pc is unspecified in the cycle after rst is first sampled with ce still 1
    always @(posedge clk) begin
        if (rst && r_ce) mask_pc <= 1; else mask_pc <= 0;
    end

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if (r_ce !== d_ce || (!mask_pc && r_pc !== d_pc)) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b stall=%b flush=%b br=%b exp pc=%h ce=%b got pc=%h ce=%b",
                                 $time, rst, stall, flush, branch_flag_i, r_pc, r_ce, d_pc, d_ce);
                end
            end
        end
    end

    task cyc;
        begin
            @(posedge clk); #0.2; mask = 0; #1.8;
        end
    endtask

    // one cycle of stimulus; rst change handled by caller
    task drive(input r, input [5:0] st, input fl, input [31:0] npc, input br, input [31:0] bt);
        begin
            if (r !== rst) mask = 1;
            rst = r; stall = st; flush = fl & (r_ce === 1'b1 || r_ce === 1'bx ? 1'b1 : 1'b0); new_pc = npc;
            branch_flag_i = br; branch_target_address_i = bt;
            cyc;
        end
    endtask

    integer i, mode;
    reg [31:0] rv;
    initial begin
        rst = 1; flush = 0; branch_flag_i = 0; stall = 0; new_pc = 0; branch_target_address_i = 0;
        // ---- initial reset: 3 edges
        cyc; cyc; cyc;
        chk = 1;
        drive(1, 0, 0, 0, 0, 0);
        drive(1, 0, 0, 0, 0, 0);
        // release; pc must stay 0 for the edge on which ce rises, then count by 4
        drive(0, 0, 0, 0, 0, 0);
        for (i = 0; i < 6; i = i + 1) drive(0, 0, 0, 0, 0, 0);
        // stall holds
        drive(0, 6'b000001, 0, 0, 0, 0);
        drive(0, 6'b000001, 0, 0, 0, 0);
        drive(0, 6'b111111, 0, 0, 0, 0);
        drive(0, 6'b111110, 0, 0, 0, 0);    // stall[5:1] alone must not stall
        drive(0, 6'b011110, 0, 0, 0, 0);
        // branch
        drive(0, 0, 0, 0, 1, 32'h0000_1000);
        drive(0, 0, 0, 0, 0, 32'h0000_2000);
        drive(0, 0, 0, 0, 1, 32'hFFFF_FFFC);     // wrap
        drive(0, 0, 0, 0, 0, 0);
        drive(0, 0, 0, 0, 0, 0);
        // branch not taken when stalled
        drive(0, 6'b000001, 0, 0, 1, 32'h0000_5000);
        drive(0, 6'b000001, 0, 0, 1, 32'h0000_6000);
        drive(0, 0, 0, 0, 0, 0);
        // flush: with and without stall, with and without branch
        drive(0, 0, 1, 32'h0000_0040, 0, 0);
        drive(0, 6'b000001, 1, 32'h0000_0080, 0, 0);
        drive(0, 6'b000001, 0, 0, 0, 0);
        drive(0, 0, 1, 32'h0000_00C0, 1, 32'h0000_9000);      // flush beats branch
        drive(0, 6'b000001, 1, 32'h0000_0100, 1, 32'h0000_9000);
        drive(0, 6'b111111, 1, 32'hFFFF_FFF0, 1, 32'h0000_9000);
        drive(0, 0, 0, 0, 0, 0);
        // reset in the middle of operation, branch/stall while ce==0 must still give pc==0
        drive(1, 0, 0, 0, 0, 0);
        drive(1, 6'b000001, 0, 0, 1, 32'h0000_7000);
        drive(0, 6'b000001, 0, 0, 1, 32'h0000_7000);       // edge with ce=0 but rst low: pc cleared although stall/branch
        drive(0, 0, 0, 0, 1, 32'h0000_7000);              // ce=1 now, branch taken
        drive(0, 0, 0, 0, 0, 0);
        // reset pulse of a single cycle
        drive(1, 0, 0, 0, 0, 0);
        drive(0, 0, 0, 0, 0, 0);
        drive(0, 0, 0, 0, 0, 0);
        drive(0, 0, 0, 0, 0, 0);
        // random stress (several mixes)
        for (mode = 0; mode < 6; mode = mode + 1) begin
            for (i = 0; i < 3000; i = i + 1) begin
                rv = $urandom;
                drive(
                    ($urandom_range(0, 63) == 0),                                  // reset ~1.5%
                    (mode == 0) ? 6'd0 : (mode == 1) ? {$urandom_range(0,31), 1'b0} : $urandom,
                    (mode == 2) ? 1'b0 : ($urandom_range(0, 7) == 0),
                    (mode == 5) ? {rv[31:2], 2'b0} : $urandom,
                    (mode == 3) ? 1'b0 : ($urandom_range(0, 3) == 0),
                    (mode == 5) ? {$urandom, 2'b0} : $urandom);
            end
        end
        // a few trailing idle cycles
        for (i = 0; i < 5; i = i + 1) drive(0, 0, 0, 0, 0, 0);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
