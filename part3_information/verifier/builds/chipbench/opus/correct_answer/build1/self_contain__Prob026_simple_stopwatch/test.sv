`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    wire [5:0] second_ref;
    wire [5:0] second_dut;
    wire [5:0] minute_ref;
    wire [5:0] minute_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_second = 0, errt_second = 0;
    reg en_second = 1'b1;     // per-output compare enable
    integer err_minute = 0, errt_minute = 0;
    reg en_minute = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_second && (second_ref !== (second_ref ^ second_dut ^ second_ref))) begin
                    if (err_second == 0) errt_second = $time;
                    err_second = err_second + 1; bad = 1'b1;
                end
                if (en_minute && (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref))) begin
                    if (err_minute == 0) errt_minute = $time;
                    err_minute = err_minute + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        rst_n = 1'b0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        repeat (3700) @(posedge clk);           // runs into the pause at minute 60
        #3 rst_n = 1'b0;                         // asynchronous reset while paused
        @(posedge clk); #3 rst_n = 1'b1;
        repeat (700) @(posedge clk);
        #3 rst_n = 1'b0; #2 rst_n = 1'b1;        // short pulse between edges
        repeat (130) @(posedge clk);
        #3 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (3700) @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", err_second, errt_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (err_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", err_minute, errt_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
