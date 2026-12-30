`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst,
    output logic [5:0] stall,
    output logic flush,
    output logic [31:0] new_pc,
    output logic branch_flag_i,
    output logic [31:0] branch_target_address_i
);
    initial begin

        rst <= 1'b1; stall <= 6'd0; flush <= 1'b0; new_pc <= 32'd0;
        branch_flag_i <= 1'b0; branch_target_address_i <= 32'd0;
        repeat (4) @(posedge clk);
        #2 rst = 1'b0;                     // release between edges
        repeat (6) @(posedge clk);         // free running: 0, 4, 8, ...
        // directed priority cases
        @(posedge clk); branch_flag_i <= 1; branch_target_address_i <= 32'h0000_1000;
        @(posedge clk); branch_flag_i <= 1; branch_target_address_i <= 32'h0000_2000; stall <= 6'b000001;
        @(posedge clk); branch_flag_i <= 0; stall <= 6'b111110;
        @(posedge clk); stall <= 6'b000001; flush <= 1; new_pc <= 32'h0000_0040;
        @(posedge clk); stall <= 6'b000000; flush <= 1; new_pc <= 32'hDEAD_BEE0; branch_flag_i <= 1; branch_target_address_i <= 32'h1234_5678;
        @(posedge clk); flush <= 0; branch_flag_i <= 0;
        @(posedge clk); stall <= 6'b000111;
        @(posedge clk); stall <= 6'b011111; branch_flag_i <= 1; branch_target_address_i <= 32'hAAAA_0000;
        @(posedge clk); stall <= 6'b000000;
        @(posedge clk); branch_flag_i <= 0;
        @(posedge clk); new_pc <= 32'hFFFF_FFFC; flush <= 1;
        @(posedge clk); flush <= 0;
        repeat (3) @(posedge clk);
        // random traffic (flush / stall / branch coincide)
        repeat (800) begin
            @(posedge clk);
            stall <= {$urandom, ($urandom % 4 == 0)};
            flush <= ($urandom % 8 == 0);
            new_pc <= $urandom;
            branch_flag_i <= ($urandom % 4 == 0);
            branch_target_address_i <= $urandom;
        end
        @(posedge clk);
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

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic [31:0] pc_ref;
    logic [31:0] pc_dut;
    logic ce_ref;
    logic ce_dut;

    wire match_pc = (pc_ref === (pc_ref ^ pc_dut ^ pc_ref));
    wire match_ce = (ce_ref === (ce_ref ^ ce_dut ^ ce_ref));
    wire tb_match = match_pc & match_ce;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst,
        .stall,
        .flush,
        .new_pc,
        .branch_flag_i,
        .branch_target_address_i );

    RefModule good1 (
        .clk,
        .rst,
        .stall,
        .flush,
        .new_pc,
        .branch_flag_i,
        .branch_target_address_i,
        .pc(pc_ref),
        .ce(ce_ref) );

    TopModule top_module1 (
        .clk,
        .rst,
        .stall,
        .flush,
        .new_pc,
        .branch_flag_i,
        .branch_target_address_i,
        .pc(pc_dut),
        .ce(ce_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_pc) begin
            if (stats1.errors_pc == 0) stats1.errortime_pc = $time;
            stats1.errors_pc = stats1.errors_pc + 1'b1;
        end
        if (!match_ce) begin
            if (stats1.errors_ce == 0) stats1.errortime_ce = $time;
            stats1.errors_ce = stats1.errors_ce + 1'b1;
        end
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

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
