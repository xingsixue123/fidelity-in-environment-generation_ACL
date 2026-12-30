`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input            clk,
    output logic     rst_n
);
    initial begin
        rst_n = 1'b1;               // power-up: state undefined until the first reset
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #20 rst_n = 1'b1;           // release mid-phase (t=22)
        repeat (40) @(posedge clk); // several full cycles of the 8-state sequence
        #2 rst_n = 1'b0;            // asynchronous reset mid-sequence (between edges)
        #4 rst_n = 1'b1;            // released before the next rising edge
        repeat (13) @(posedge clk);
        #7 rst_n = 1'b0;            // reset held over a few edges
        repeat (3) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (30) @(posedge clk);
        // random short resets
        repeat (20) begin
            repeat ($urandom_range(1, 12)) @(posedge clk);
            #($urandom_range(1, 4)) rst_n = 1'b0;
            #($urandom_range(1, 12)) rst_n = 1'b1;
        end
        repeat (20) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_Q = 0, errortime_Q = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic [3:0] Q_ref, Q_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (Q_ref !== (Q_ref ^ Q_dut ^ Q_ref)) begin
                if (errors_Q == 0) errortime_Q = $time;
                errors_Q++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", errors_Q, errortime_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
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
