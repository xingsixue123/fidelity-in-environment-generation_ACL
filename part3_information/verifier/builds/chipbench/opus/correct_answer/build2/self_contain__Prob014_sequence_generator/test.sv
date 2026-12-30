`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// rst_n changes right after a negedge or at explicit off-edge times (asynchronous reset).
// data is compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire  data_ref, data_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_d = 0, errt_d = 0;
    integer seed = 6;

    task automatic check();
        samples++;
        if (data_ref !== data_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_d == 0) errt_d = $time;
            err_d++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    initial begin
        void'($urandom(seed));
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        repeat (40) @(negedge clk);

        // reset asserted between edges at every phase of the 6-cycle sequence
        for (int k = 0; k < 6; k++) begin
            repeat (k) @(negedge clk);
            @(posedge clk); #2 rst_n = 1'b0;
            repeat (1 + k % 2) @(negedge clk);
            rst_n = 1'b1;
            repeat (13) @(negedge clk);
        end

        // short reset pulses covering no clock edge, at every phase
        for (int k = 0; k < 6; k++) begin
            repeat (k) @(negedge clk);
            @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
            repeat (14) @(negedge clk);
        end
        for (int k = 0; k < 6; k++) begin
            repeat (k + 1) @(negedge clk);
            #2 rst_n = 1'b0; #2 rst_n = 1'b1;   // pulse in the low half of the clock
            repeat (9) @(negedge clk);
        end

        // long reset, then a long free run
        @(negedge clk); rst_n = 1'b0;
        repeat (5) @(negedge clk);
        rst_n = 1'b1;
        repeat (60) @(negedge clk);
        // random reset events
        for (int k = 0; k < 20; k++) begin
            repeat ($urandom_range(1, 15)) @(negedge clk);
            if ($urandom_range(0, 1)) begin
                rst_n = 1'b0;
                repeat ($urandom_range(1, 3)) @(negedge clk);
                rst_n = 1'b1;
            end else begin
                @(posedge clk); #($urandom_range(1, 3)) rst_n = 1'b0;
                #1 rst_n = 1'b1;
            end
        end
        repeat (20) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", err_d, errt_d);
        else $display("Hint: Output '%s' has no mismatches.", "data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
