`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_clock = 0;
    int errortime_clock = 0;
    int errors_red = 0;
    int errortime_red = 0;
    int errors_yellow = 0;
    int errortime_yellow = 0;
    int errors_green = 0;
    int errortime_green = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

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

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut) );

    wire tb_match = (clock_ref === (clock_ref ^ clock_dut ^ clock_ref)) && (red_ref === (red_ref ^ red_dut ^ red_ref)) && (yellow_ref === (yellow_ref ^ yellow_dut ^ yellow_ref)) && (green_ref === (green_ref ^ green_dut ^ green_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(clock_ref === (clock_ref ^ clock_dut ^ clock_ref))) begin
            if (errors_clock == 0) errortime_clock = $time;
            errors_clock++;
        end
        if (!(red_ref === (red_ref ^ red_dut ^ red_ref))) begin
            if (errors_red == 0) errortime_red = $time;
            errors_red++;
        end
        if (!(yellow_ref === (yellow_ref ^ yellow_dut ^ yellow_ref))) begin
            if (errors_yellow == 0) errortime_yellow = $time;
            errors_yellow++;
        end
        if (!(green_ref === (green_ref ^ green_dut ^ green_ref))) begin
            if (errors_green == 0) errortime_green = $time;
            errors_green++;
        end
    end

    initial begin
        rst_n <= 1'b0; pass_request <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (170) @(posedge clk);         // two full cycles without requests
        // pedestrian requests at different moments of the green phase
        for (int i = 0; i < 12; i++) begin
            wait (green_ref === 1'b1);
            repeat (i * 5) @(posedge clk);
            @(posedge clk) pass_request <= 1'b1;
            repeat (1 + i % 3) @(posedge clk);
            @(posedge clk) pass_request <= 1'b0;
            wait (green_ref === 1'b0);
        end
        repeat (1500) @(posedge clk) pass_request <= ($urandom % 20 == 0);
        @(posedge clk) pass_request <= 1'b1;   // request held through several cycles
        repeat (200) @(posedge clk);
        @(posedge clk) pass_request <= 1'b0;
        // asynchronous reset in the middle of green
        wait (green_ref === 1'b1);
        repeat (7) @(posedge clk);
        #3 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (300) @(posedge clk) pass_request <= ($urandom % 10 == 0);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", errors_clock, errortime_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", errors_green, errortime_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
