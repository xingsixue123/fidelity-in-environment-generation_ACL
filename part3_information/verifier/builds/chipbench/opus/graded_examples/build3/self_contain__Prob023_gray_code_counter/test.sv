`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input            clk,
    output logic     rst_n
);
    // All rst_n changes happen at posedge+{1,2,3,6,7,8}: never on a clock edge
    // (edges at posedge+0/+5) and never at a sample point (posedge+4/+9).
    function automatic int safe_ofs();
        int r;
        r = $urandom_range(0, 5);
        return (r < 3) ? r + 1 : r + 3;
    endfunction

    initial begin
        rst_n = 1'b1;               // power-up: state undefined until the first reset
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #20 rst_n = 1'b1;           // release mid-phase (t=22): first rising edge with rst_n high is t=25
        repeat (80) @(posedge clk); // 2.5 full cycles of the 16-value sequence (32 clocks each)
        #2 rst_n = 1'b0;            // asynchronous reset mid-sequence (between edges, no edge while low)
        #4 rst_n = 1'b1;            // released before the next rising edge
        repeat (13) @(posedge clk); // reset at the other count phase (odd number of edges)
        #3 rst_n = 1'b0;
        #3 rst_n = 1'b1;
        repeat (40) @(posedge clk);
        #7 rst_n = 1'b0;            // reset held over a few edges
        repeat (3) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (37) @(posedge clk);
        #1 rst_n = 1'b0;            // reset just after a rising edge
        #7 rst_n = 1'b1;            // released shortly before the next rising edge
        repeat (70) @(posedge clk);
        // random resets: short pulses between two edges and longer ones spanning edges
        repeat (40) begin
            repeat ($urandom_range(1, 40)) @(posedge clk);
            if ($urandom_range(0, 2) == 0) begin
                #(safe_ofs()) rst_n = 1'b0;          // spans 1..4 rising edges
                repeat ($urandom_range(1, 4)) @(posedge clk);
                #(safe_ofs()) rst_n = 1'b1;
            end else begin
                #($urandom_range(1, 3)) rst_n = 1'b0; // pulse with no rising edge while low
                #5 rst_n = 1'b1;                      // released at posedge+6..8
            end
        end
        repeat (40) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_gray_out = 0, errortime_gray_out = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic [3:0] gray_out_ref, gray_out_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_out_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (gray_out_ref !== (gray_out_ref ^ gray_out_dut ^ gray_out_ref)) begin
                if (errors_gray_out == 0) errortime_gray_out = $time;
                errors_gray_out++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_gray_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", errors_gray_out, errortime_gray_out);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");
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
