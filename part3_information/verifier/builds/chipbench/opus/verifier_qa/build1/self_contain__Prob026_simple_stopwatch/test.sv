`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_second = 0;
    int errortime_second = 0;
    int errors_minute = 0;
    int errortime_minute = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [5:0] second_ref;
    logic [5:0] second_dut;
    logic [5:0] minute_ref;
    logic [5:0] minute_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut) );

    wire tb_match = (second_ref === (second_ref ^ second_dut ^ second_ref)) && (minute_ref === (minute_ref ^ minute_dut ^ minute_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(second_ref === (second_ref ^ second_dut ^ second_ref))) begin
            if (errors_second == 0) errortime_second = $time;
            errors_second++;
        end
        if (!(minute_ref === (minute_ref ^ minute_dut ^ minute_ref))) begin
            if (errors_minute == 0) errortime_minute = $time;
            errors_minute++;
        end
    end

    initial begin
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (130) @(posedge clk);
        #3 rst_n = 1'b0;                     // early reset
        @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (3700) @(posedge clk);        // through all minutes; freezes at minute 60
        repeat (150) @(posedge clk);
        #3 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (200) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", errors_second, errortime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (errors_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", errors_minute, errortime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");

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
