`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    wire [5:0] second_ref, second_dut, minute_ref, minute_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

    integer errors = 0, samples = 0, err_second = 0, err_minute = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(second_ref, second_dut, 6)) begin e = 1'b1; err_second++; end
        if (bad_bits(minute_ref, minute_dut, 6)) begin e = 1'b1; err_minute++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    initial begin
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        cyc(3);
        rst_n = 1'b1;
        // run 1: all the way to the pause (minute reaches 60 after 3601 edges) and well beyond
        cyc(3700);
        cyc(60);
        // reset between edges while paused
        #3 rst_n = 1'b0;
        cyc(2);
        #3 rst_n = 1'b1;
        // a few seconds, then reset between edges in the middle of a run
        cyc(37);
        #3 rst_n = 1'b0;
        #2 rst_n = 1'b1;                 // short pulse between two edges
        cyc(130);                        // second wraps twice, minute = 2
        // reset exactly while second shows 60 (edge 60 after release)
        rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1;
        cyc(60);
        #3 rst_n = 1'b0;                 // second = 60 now
        cyc(1);
        rst_n = 1'b1;
        cyc(61);                         // second 60 -> 1 with minute 1
        cyc(10);
        // run 2: again to the pause, from a mid-run restart
        #5 rst_n = 1'b0;
        #1 rst_n = 1'b1;
        cyc(3690);
        cyc(30);
        // run 3: reset released and quickly reset again
        rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1;
        cyc(200);
        $finish;
    end

    final begin
        if (err_second) $display("Hint: Output 'second' has %0d mismatching samples.", err_second);
        else            $display("Hint: Output 'second' has no mismatches.");
        if (err_minute) $display("Hint: Output 'minute' has %0d mismatching samples.", err_minute);
        else            $display("Hint: Output 'minute' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
