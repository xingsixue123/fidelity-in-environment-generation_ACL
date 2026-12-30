`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic pass_request
);

    task automatic run(input int n, input int pct);
        repeat (n) begin @(posedge clk); pass_request <= ($urandom % 1000 < pct); end
    endtask

    initial begin

        rst_n <= 1'b0; pass_request <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        run(200, 0);              // two full undisturbed cycles
        run(400, 15);             // sparse pedestrian requests
        run(300, 300);            // frequent requests
        run(150, 1000);           // request held high
        run(300, 40);
        run(37, 0);
        #2 rst_n = 1'b0;          // asynchronous reset mid-run
        run(3, 0);
        #2 rst_n = 1'b1;
        run(250, 20);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_clock;
        int errortime_clock;
        int errors_red;
        int errortime_red;
        int errors_yellow;
        int errortime_yellow;
        int errors_green;
        int errortime_green;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic pass_request;
    logic [7:0] clock_ref;
    logic [7:0] clock_dut;
    logic red_ref;
    logic red_dut;
    logic yellow_ref;
    logic yellow_dut;
    logic green_ref;
    logic green_dut;

    wire match_clock = (clock_ref === (clock_ref ^ clock_dut ^ clock_ref));
    wire match_red = (red_ref === (red_ref ^ red_dut ^ red_ref));
    wire match_yellow = (yellow_ref === (yellow_ref ^ yellow_dut ^ yellow_ref));
    wire match_green = (green_ref === (green_ref ^ green_dut ^ green_ref));
    wire tb_match = match_clock & match_red & match_yellow & match_green;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .pass_request );

    RefModule good1 (
        .clk,
        .rst_n,
        .pass_request,
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .pass_request,
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut) );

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
        if (!match_clock) begin
            if (stats1.errors_clock == 0) stats1.errortime_clock = $time;
            stats1.errors_clock = stats1.errors_clock + 1'b1;
        end
        if (!match_red) begin
            if (stats1.errors_red == 0) stats1.errortime_red = $time;
            stats1.errors_red = stats1.errors_red + 1'b1;
        end
        if (!match_yellow) begin
            if (stats1.errors_yellow == 0) stats1.errortime_yellow = $time;
            stats1.errors_yellow = stats1.errors_yellow + 1'b1;
        end
        if (!match_green) begin
            if (stats1.errors_green == 0) stats1.errortime_green = $time;
            stats1.errors_green = stats1.errors_green + 1'b1;
        end
    end

    final begin
        if (stats1.errors_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", stats1.errors_clock, stats1.errortime_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (stats1.errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", stats1.errors_red, stats1.errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (stats1.errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", stats1.errors_yellow, stats1.errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (stats1.errors_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", stats1.errors_green, stats1.errortime_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");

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
