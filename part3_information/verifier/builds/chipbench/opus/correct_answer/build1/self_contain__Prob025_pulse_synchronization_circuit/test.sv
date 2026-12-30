`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  data_in;
    wire data_out_ref;
    wire data_out_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_data_out = 0, errt_data_out = 0;
    reg en_data_out = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    // clk_fast: period 10 ps, rising edges at 5 + 10k.  clk_slow: exactly 10x slower, rising
    // edges at 2 + 100k in the first half of the test and at 8 + 100k in the second half, so
    // edges of the two clocks never coincide.
    reg clk_fast = 1'b0, clk_slow = 1'b0;
    integer slow_shift = 0;
    initial forever #5 clk_fast = ~clk_fast;
    initial begin #2 clk_slow = 1'b1; forever begin #50 clk_slow = ~clk_slow; if (slow_shift && clk_slow) begin #6; slow_shift = 0; end end end
    reg started = 1'b0;
    always @(posedge clk_fast) begin #2; if (started) check(); end
    always @(posedge clk_slow) begin #1; if (started) check(); end

    RefModule good1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_data_out && (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
                    if (err_data_out == 0) errt_data_out = $time;
                    err_data_out = err_data_out + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, gap;
    task pulse;              // one clk_fast cycle with data_in=1
        begin @(posedge clk_fast) data_in <= 1'b1; @(posedge clk_fast) data_in <= 1'b0; end
    endtask
    integer tN;
    task straddle;           // data_in high at the two clk_fast edges around a clk_slow edge
        begin
            @(posedge clk_slow);
            tN = $time + 100;                      // next clk_slow rising edge
            @(posedge clk_fast);
            while ($time + 20 < tN) @(posedge clk_fast);
            data_in <= 1'b1;                       // sampled at the last fast edge before tN ...
            @(posedge clk_fast);
            @(posedge clk_fast) data_in <= 1'b0;   // ... and at the first one after tN
        end
    endtask
    initial begin
        rst_n = 1'b0; data_in = 1'b0;
        @(posedge clk_fast); started = 1'b1;
        repeat (30) @(posedge clk_fast);
        #3 rst_n = 1'b1;
        for (i = 0; i < 360; i = i + 1) begin
            if (i == 180) slow_shift = 1;
            gap = 40 + {$random} % 50;           // >= 4 slow periods between pulses
            repeat (gap) @(posedge clk_fast);
            if (({$random} % 8) == 0) straddle;
            else pulse;
            if (({$random} % 40) == 0) begin
                // wait for the output pulse and reset asynchronously while it is high
                while (data_out_ref !== 1'b1) @(posedge clk_fast);
                #3 rst_n = 1'b0;
                repeat (2 + {$random} % 20) @(posedge clk_fast);
                #3 rst_n = 1'b1;
            end
        end
        repeat (60) @(posedge clk_fast);
        #1 $finish;
    end


    final begin
        if (err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_data_out, errt_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
