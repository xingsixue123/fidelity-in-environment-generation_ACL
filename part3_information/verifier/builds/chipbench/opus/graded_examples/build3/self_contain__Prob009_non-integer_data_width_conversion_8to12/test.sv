`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input              clk,
    output logic       rst_n,
    output logic       valid_in,
    output logic [7:0] data_in
);
    // synchronous inputs change 2 time units after the rising edge (posedges at 5, 15, ...)
    task automatic cyc(input logic v);
        @(posedge clk); #2;
        valid_in = v;
        data_in  = $urandom;
    endtask

    int i, k;
    initial begin
        rst_n = 1'b1; valid_in = 1'b0; data_in = 8'd0;
        #2 rst_n = 1'b0;                     // asynchronous assertion before the first edge
        valid_in = 1'b1; data_in = 8'hA5;    // inputs during reset are ignored
        repeat (2) @(posedge clk);
        #4 rst_n = 1'b1;                     // release mid-phase
        // full-speed back-to-back groups
        repeat (36) cyc(1'b1);
        // random gaps (0..5 idle cycles) between inputs
        repeat (90) begin
            repeat ($urandom_range(0, 5)) cyc(1'b0);
            cyc(1'b1);
        end
        // single input followed by a long wait (no output until the 2nd input)
        cyc(1'b1);
        repeat (12) cyc(1'b0);
        repeat (5) cyc(1'b1);
        repeat (8) cyc(1'b0);
        // asynchronous resets after k inputs (k = 0..4), asserted and released between edges
        for (k = 0; k <= 4; k++) begin
            for (i = 0; i < k; i++) cyc(1'b1);
            @(posedge clk);
            #($urandom_range(1, 4)) rst_n = 1'b0;
            valid_in = $urandom; data_in = $urandom;
            #($urandom_range(1, 3)) rst_n = 1'b1;   // released before the next rising edge
            valid_in = 1'b1;
            repeat (9) cyc(1'b1);
            repeat ($urandom_range(0, 2)) cyc(1'b0);
        end
        // reset held over several edges with valid_in high
        @(posedge clk); #6 rst_n = 1'b0;
        repeat (3) begin @(posedge clk); #2 valid_in = 1'b1; data_in = $urandom; end
        #3 rst_n = 1'b1;
        repeat (20) cyc(1'b1);
        // random traffic with sporadic resets
        repeat (3000) begin
            cyc(($urandom % 100) < 60);
            if (($urandom % 250) == 0) begin
                #($urandom_range(1, 3)) rst_n = 1'b0;
                #($urandom_range(1, 3)) rst_n = 1'b1;
            end
        end
        repeat (30) cyc(1'b1);
        repeat (4) cyc(1'b0);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_valid_out = 0, errortime_valid_out = 0;
    int errors_data_out  = 0, errortime_data_out  = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic        rst_n, valid_in;
    logic [7:0]  data_in;
    logic        valid_out_ref, valid_out_dut;
    logic [11:0] data_out_ref,  data_out_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_dut), .data_out(data_out_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) begin
                if (errors_valid_out == 0) errortime_valid_out = $time;
                errors_valid_out++; bad = 1'b1;
            end
            if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
                if (errors_data_out == 0) errortime_data_out = $time;
                errors_data_out++; bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", errors_valid_out, errortime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #3000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
