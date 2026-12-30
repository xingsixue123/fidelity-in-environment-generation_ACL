`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Asynchronous active-low reset (no other inputs). The run goes all the way to minute==60
// (pause: second stays 1, minute stays 60) and stays paused for a while; asynchronous resets
// are applied off-edge (also during the pause and at second==60) plus a short pulse that
// covers no clock edge. Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire [5:0] second_ref, minute_ref, second_dut, minute_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_s = 0, errt_s = 0, err_m = 0, errt_m = 0;

    task automatic check();
        samples++;
        if ({second_ref, minute_ref} !== {second_dut, minute_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (second_ref !== second_dut) begin if (err_s == 0) errt_s = $time; err_s++; end
        if (minute_ref !== minute_dut) begin if (err_m == 0) errt_m = $time; err_m++; end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    initial begin
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                        // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        repeat (130) @(negedge clk);            // two minute carries

        // asynchronous reset between edges
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        repeat (75) @(negedge clk);

        // short reset pulse covering no clock edge
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;

        // run until minute reaches 60, then stay paused for a while
        repeat (60*60 + 120) @(negedge clk);

        // asynchronous reset during the pause, released in the high clock phase
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        @(posedge clk); #2 rst_n = 1'b1;
        repeat (59) @(negedge clk);

        // asynchronous reset while second is 60 (before the carry edge)
        while (second_ref !== 6'd60) @(negedge clk);
        #2 rst_n = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (125) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_s) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", err_s, errt_s);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (err_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", err_m, errt_m);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
