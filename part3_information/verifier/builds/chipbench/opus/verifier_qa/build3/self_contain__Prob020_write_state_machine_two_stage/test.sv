`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst,
    output logic data
);
    initial begin

        rst <= 1'b0; data <= 1'b1;
        repeat (3) @(posedge clk);
        #2 rst = 1'b1;
        repeat (10) begin @(posedge clk); data <= 1'b1; end
        repeat (5)  begin @(posedge clk); data <= 1'b0; end
        repeat (4)  begin @(posedge clk); data <= 1'b1; end
        repeat (2)  begin @(posedge clk); data <= 1'b0; end
        repeat (600) begin @(posedge clk); data <= ($urandom % 3 != 0); end
        repeat (4)  begin @(posedge clk); data <= 1'b1; end
        #2 rst = 1'b0;             // asynchronous reset while in S4
        repeat (2)  begin @(posedge clk); data <= 1'b1; end
        #2 rst = 1'b1;
        repeat (200) begin @(posedge clk); data <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_flag;
        int errortime_flag;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst;
    logic data;
    logic flag_ref;
    logic flag_dut;

    wire match_flag = (flag_ref === (flag_ref ^ flag_dut ^ flag_ref));
    wire tb_match = match_flag;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst,
        .data );

    RefModule good1 (
        .clk,
        .rst,
        .data,
        .flag(flag_ref) );

    TopModule top_module1 (
        .clk,
        .rst,
        .data,
        .flag(flag_dut) );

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
        if (!match_flag) begin
            if (stats1.errors_flag == 0) stats1.errortime_flag = $time;
            stats1.errors_flag = stats1.errors_flag + 1'b1;
        end
    end

    final begin
        if (stats1.errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", stats1.errors_flag, stats1.errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");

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
