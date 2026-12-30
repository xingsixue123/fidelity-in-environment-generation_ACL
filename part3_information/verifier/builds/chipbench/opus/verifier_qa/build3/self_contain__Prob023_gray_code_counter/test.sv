`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n
);
    initial begin

        rst_n <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (75) @(posedge clk);
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (40) @(posedge clk);
        #2 rst_n = 1'b0;
        @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (70) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_gray_out;
        int errortime_gray_out;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [3:0] gray_out_ref;
    logic [3:0] gray_out_dut;

    wire match_gray_out = (gray_out_ref === (gray_out_ref ^ gray_out_dut ^ gray_out_ref));
    wire tb_match = match_gray_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n );

    RefModule good1 (
        .clk,
        .rst_n,
        .gray_out(gray_out_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .gray_out(gray_out_dut) );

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
        if (!match_gray_out) begin
            if (stats1.errors_gray_out == 0) stats1.errortime_gray_out = $time;
            stats1.errors_gray_out = stats1.errors_gray_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_gray_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", stats1.errors_gray_out, stats1.errortime_gray_out);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");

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
