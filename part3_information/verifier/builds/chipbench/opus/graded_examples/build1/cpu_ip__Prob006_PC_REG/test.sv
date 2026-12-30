`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic        rst,
    output logic [5:0]  stall,
    output logic        flush,
    output logic [31:0] new_pc,
    output logic        branch_flag_i,
    output logic [31:0] branch_target_address_i
);
    task automatic tb_idle();
        stall <= 6'b0; flush <= 1'b0; branch_flag_i <= 1'b0;
    endtask

    initial begin
        // Reset asserted at time 0; flush/branch during reset must not matter (ce = 0 -> pc = 0)
        rst <= 1'b1; stall <= 6'b0; flush <= 1'b0; new_pc <= 32'h0; branch_flag_i <= 1'b0; branch_target_address_i <= 32'h0;
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h00001234; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h00005678;
        @(posedge clk); flush <= 1'b0; stall <= 6'b000001;
        @(posedge clk); rst <= 1'b0; tb_idle();

        // Free running: pc advances by 4
        repeat (6) @(posedge clk);

        // stall[0] = 1: hold
        @(posedge clk); stall <= 6'b000001;
        repeat (3) @(posedge clk);
        // stall[0] = 1 with a branch: branch not taken, pc holds
        @(posedge clk); branch_flag_i <= 1'b1; branch_target_address_i <= 32'h00000400;
        @(posedge clk); stall <= 6'b111111;
        // only upper stall bits set: pc keeps advancing / branch is taken
        @(posedge clk); stall <= 6'b111110; branch_flag_i <= 1'b0;
        repeat (2) @(posedge clk);
        @(posedge clk); branch_flag_i <= 1'b1; branch_target_address_i <= 32'h00000800;
        @(posedge clk); tb_idle();

        // Branches: single, back-to-back, branch to an unaligned address
        @(posedge clk); branch_flag_i <= 1'b1; branch_target_address_i <= 32'h00010000;
        @(posedge clk); branch_target_address_i <= 32'h00020000;
        @(posedge clk); branch_target_address_i <= 32'h00000003;
        @(posedge clk); branch_flag_i <= 1'b0;
        repeat (2) @(posedge clk);

        // Flush: alone, with stall[0] (must still update), with a branch (flush wins), back-to-back
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h0000A000;
        @(posedge clk); flush <= 1'b0;
        @(posedge clk); stall <= 6'b000001;
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h0000B000;
        @(posedge clk); flush <= 1'b0;
        @(posedge clk); stall <= 6'b0;
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h0000C000; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h0000D000;
        @(posedge clk); new_pc <= 32'h0000E000; stall <= 6'b000001;
        @(posedge clk); new_pc <= 32'h0000F000; stall <= 6'b0; branch_flag_i <= 1'b0;
        @(posedge clk); tb_idle();
        repeat (2) @(posedge clk);

        // Wrap-around of pc + 4
        @(posedge clk); branch_flag_i <= 1'b1; branch_target_address_i <= 32'hFFFFFFF4;
        @(posedge clk); branch_flag_i <= 1'b0;
        repeat (5) @(posedge clk);

        // Synchronous reset mid-test (asserted for 2 edges) while pc is non-trivial; flush/branch active meanwhile
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h12345678;
        @(posedge clk); flush <= 1'b0;
        repeat (2) @(posedge clk);
        @(posedge clk); rst <= 1'b1; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h00000100;
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h00000200; branch_flag_i <= 1'b0;
        @(posedge clk); rst <= 1'b0; flush <= 1'b0;
        repeat (4) @(posedge clk);

        // Reset asserted for exactly one edge
        @(posedge clk); rst <= 1'b1;
        @(posedge clk); rst <= 1'b0;
        repeat (4) @(posedge clk);

        // Reset asserted mid-cycle (away from the edge) covering one rising edge
        @(posedge clk); branch_flag_i <= 1'b1; branch_target_address_i <= 32'h00003000;
        @(posedge clk); branch_flag_i <= 1'b0;
        #2 rst <= 1'b1;
        @(posedge clk); #2 rst <= 1'b0;
        repeat (4) @(posedge clk);

        // Short reset pulse between two rising edges (no edge sees rst=1): must have no effect
        @(posedge clk); #2 rst <= 1'b1;
        @(negedge clk); #1 rst <= 1'b0;
        repeat (4) @(posedge clk);

        // Random section
        repeat (3000) begin
            @(posedge clk);
            rst                     <= ($urandom_range(0, 59) == 0);
            stall                   <= {5'($urandom), ($urandom_range(0, 3) == 0)};
            flush                   <= ($urandom_range(0, 9) == 0);
            new_pc                  <= ($urandom_range(0, 1) == 0) ? {$urandom_range(0, 32'h3FFFFFFF), 2'b00} : $urandom;
            branch_flag_i           <= ($urandom_range(0, 3) == 0);
            branch_target_address_i <= ($urandom_range(0, 1) == 0) ? {$urandom_range(0, 32'h3FFFFFFF), 2'b00} : $urandom;
        end
        @(posedge clk); tb_idle(); rst <= 1'b0;
        repeat (3) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_pc;
        int errortime_pc;
        int errors_ce;
        int errortime_ce;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst;
    logic [5:0]  stall;
    logic        flush;
    logic [31:0] new_pc;
    logic        branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic [31:0] pc_ref, pc_dut;
    logic        ce_ref, ce_dut;

    stimulus_gen stim1 (.clk, .rst, .stall, .flush, .new_pc, .branch_flag_i, .branch_target_address_i);

    RefModule good1 (
        .clk, .rst, .stall, .flush, .new_pc, .branch_flag_i, .branch_target_address_i,
        .pc(pc_ref), .ce(ce_ref));

    TopModule top_module1 (
        .clk, .rst, .stall, .flush, .new_pc, .branch_flag_i, .branch_target_address_i,
        .pc(pc_dut), .ce(ce_dut));

    // X/Z in the reference output means "don't care" (pc before the first reset has taken effect);
    // X/Z in the DUT output where the reference is known is a mismatch.
    wire tb_match = ( { pc_ref, ce_ref } === ( { pc_ref, ce_ref } ^ { pc_dut, ce_dut } ^ { pc_ref, ce_ref } ) );

    // Sample 1 time unit before every clock edge (both phases), away from the active edge,
    // so designs using blocking assignments or different scheduling are not hit by races.
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref)) begin
            if (stats1.errors_pc == 0) stats1.errortime_pc = $time;
            stats1.errors_pc++;
        end
        if (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref)) begin
            if (stats1.errors_ce == 0) stats1.errortime_ce = $time;
            stats1.errors_ce++;
        end
        #1;
    end

    final begin
        if (stats1.errors_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", stats1.errors_pc, stats1.errortime_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (stats1.errors_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", stats1.errors_ce, stats1.errortime_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
