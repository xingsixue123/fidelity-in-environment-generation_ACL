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
        repeat (150) @(posedge clk);
        #2 rst_n = 1'b0;            // asynchronous reset mid-count
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (3700) @(posedge clk);   // reaches minute 60 and stays frozen
        #2 rst_n = 1'b0;
        @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (130) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_second;
        int errortime_second;
        int errors_minute;
        int errortime_minute;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [5:0] second_ref;
    logic [5:0] second_dut;
    logic [5:0] minute_ref;
    logic [5:0] minute_dut;

    wire match_second = (second_ref === (second_ref ^ second_dut ^ second_ref));
    wire match_minute = (minute_ref === (minute_ref ^ minute_dut ^ minute_ref));
    wire tb_match = match_second & match_minute;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n );

    RefModule good1 (
        .clk,
        .rst_n,
        .second(second_ref),
        .minute(minute_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .second(second_dut),
        .minute(minute_dut) );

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
        if (!match_second) begin
            if (stats1.errors_second == 0) stats1.errortime_second = $time;
            stats1.errors_second = stats1.errors_second + 1'b1;
        end
        if (!match_minute) begin
            if (stats1.errors_minute == 0) stats1.errortime_minute = $time;
            stats1.errors_minute = stats1.errors_minute + 1'b1;
        end
    end

    final begin
        if (stats1.errors_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", stats1.errors_second, stats1.errortime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (stats1.errors_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", stats1.errors_minute, stats1.errortime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
