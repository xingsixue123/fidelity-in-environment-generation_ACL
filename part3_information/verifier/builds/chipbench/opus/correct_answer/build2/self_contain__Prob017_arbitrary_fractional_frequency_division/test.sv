`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Asynchronous active-low reset ("clk_out is 0 while rst is low"): reset is asserted at
// off-edge times (also while clk_out is high) and with a short pulse covering no clock edge;
// after every release the divider restarts (clk_out rises at the first clk_in rising edge).
// clk_out is compared 1 ps before and 1 ps after every clk_in edge (both edges).
module tb();
    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    wire clk_out_ref, clk_out_dut;

    RefModule good1 (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
    TopModule top_module1 (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_o = 0, errt_o = 0;

    task automatic check();
        samples++;
        if (clk_out_ref !== clk_out_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_o == 0) errt_o = $time;
            err_o++;
        end
    endtask

    // samples at edge-1 and edge+1: 4,6, 9,11, 14,16, ...
    initial begin
        #4;
        forever begin check(); #2; check(); #3; end
    end

    // wait until the reference output has the requested level right after a posedge
    task automatic wait_level(input logic lvl);
        @(posedge clk_in); #2;
        while (clk_out_ref !== lvl) begin @(posedge clk_in); #2; end
    endtask

    initial begin
        rst = 1'b1;
        #1 rst = 1'b0;                          // asynchronous reset from the start
        repeat (2) @(negedge clk_in);
        #2 rst = 1'b1;                          // release in the low phase of clk_in
        repeat (87*12 + 10) @(negedge clk_in);  // 12 full 87-cycle frames (an off-by-one frame length drifts out)

        // asynchronous reset while clk_out is high (must drop at once)
        wait_level(1'b1);
        rst = 1'b0;                             // posedge + 2
        repeat (3) @(negedge clk_in);
        #2 rst = 1'b1;
        repeat (87 + 30) @(negedge clk_in);

        // asynchronous reset in the middle of a 9-cycle period, released in the high phase
        repeat (33) @(posedge clk_in);
        #3 rst = 1'b0;
        repeat (2) @(posedge clk_in);
        #2 rst = 1'b1;
        repeat (87*2 + 7) @(negedge clk_in);

        // short reset pulse covering no clock edge, while clk_out is high
        wait_level(1'b1);
        rst = 1'b0; #2 rst = 1'b1;              // posedge+2 .. posedge+4
        repeat (87 + 45) @(negedge clk_in);

        // short reset pulse covering no clock edge, while clk_out is low (counters must restart)
        wait_level(1'b0);
        @(posedge clk_in); @(negedge clk_in); #1 rst = 1'b0; #3 rst = 1'b1;
        repeat (87 + 20) @(negedge clk_in);

        // resets at several points of the frame (even and odd periods)
        for (int k = 0; k < 6; k++) begin
            repeat (11 + 13*k) @(posedge clk_in);
            #1 rst = 1'b0;
            repeat (1 + k % 3) @(negedge clk_in);
            if (k % 2) #3 rst = 1'b1;           // low phase
            else begin @(posedge clk_in); #3 rst = 1'b1; end  // high phase
        end
        repeat (87*2 + 3) @(negedge clk_in);
        #2 $finish;
    end

    final begin
        if (err_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", err_o, errt_o);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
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
