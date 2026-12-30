`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input            clk,
    output logic     rst_n
);
    // Clock: rising edges at 5+10k, falling edges at 10k; samples at edge-1.
    // All rst_n changes happen at posedge+{1,2,3,6,7,8}: never on a clock edge
    // and never at a sample point.
    function automatic int safe_ofs();
        int r;
        r = $urandom_range(0, 5);
        return (r < 3) ? r + 1 : r + 3;
    endfunction

    task automatic pulse_reset();   // async pulse with no rising edge while low
        #($urandom_range(1, 3)) rst_n = 1'b0;
        #5 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b1;               // power-up: state undefined until the first reset
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #20 rst_n = 1'b1;           // release mid-phase (t=22): first rising edge with rst_n high is t=25
        repeat (150) @(posedge clk);    // two second-wraps (minute 0 -> 2), second = 30
        pulse_reset();                  // async reset mid-count
        repeat (60) @(posedge clk);     // second == 60 now
        pulse_reset();                  // reset exactly while second == 60
        repeat (61) @(posedge clk);     // second == 1, minute == 1 (just wrapped)
        pulse_reset();
        repeat (125) @(posedge clk);
        #7 rst_n = 1'b0;                // reset held over a few rising edges
        repeat (3) @(posedge clk);
        #3 rst_n = 1'b1;
        // random resets during the first minutes
        repeat (12) begin
            repeat ($urandom_range(1, 200)) @(posedge clk);
            if ($urandom_range(0, 2) == 0) begin
                #(safe_ofs()) rst_n = 1'b0;
                repeat ($urandom_range(1, 3)) @(posedge clk);
                #(safe_ofs()) rst_n = 1'b1;
            end else pulse_reset();
        end
        // full uninterrupted run: minute reaches 60 after 3601 edges, then pause
        repeat (3601 + 300) @(posedge clk);
        pulse_reset();                  // reset while paused
        repeat (3601 + 100) @(posedge clk); // second full run to the pause
        #6 rst_n = 1'b0;                // reset held over edges while paused
        repeat (4) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (100) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_second = 0, errortime_second = 0;
    int errors_minute = 0, errortime_minute = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic [5:0] second_ref, second_dut;
    logic [5:0] minute_ref, minute_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if ({second_ref, minute_ref} !== ({second_ref, minute_ref} ^ {second_dut, minute_dut} ^ {second_ref, minute_ref})) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            if (second_ref !== (second_ref ^ second_dut ^ second_ref)) begin
                if (errors_second == 0) errortime_second = $time;
                errors_second++;
            end
            if (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref)) begin
                if (errors_minute == 0) errortime_minute = $time;
                errors_minute++;
            end
            #5;
        end
    end

    final begin
        if (errors_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", errors_second, errortime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (errors_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", errors_minute, errortime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
