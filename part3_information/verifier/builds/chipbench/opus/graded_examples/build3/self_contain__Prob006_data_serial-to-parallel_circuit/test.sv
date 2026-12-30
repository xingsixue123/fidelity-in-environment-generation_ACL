`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input            clk,
    output logic     rst_n,
    output logic     valid_a,
    output logic     data_a
);
    // inputs change 2 time units after the rising edge (posedges at 5, 15, 25, ...)
    task automatic cyc(input logic v);
        @(posedge clk); #2;
        valid_a = v;
        data_a  = $urandom;
    endtask

    // asynchronous reset pulse placed between clock edges
    task automatic async_reset(input int pre, input int width);
        #(pre) rst_n = 1'b0;
        #(width) rst_n = 1'b1;
    endtask

    int i, k;
    initial begin
        rst_n = 1'b1; valid_a = 1'b0; data_a = 1'b0;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        valid_a = 1'b1; data_a = 1'b1;   // bits during reset must be ignored
        repeat (2) @(posedge clk);
        #4 rst_n = 1'b1;                 // release mid-phase with valid_a held high:
                                         // the bit at the next edge is NOT received (ready_a=0)
        // full-speed back-to-back words
        repeat (60) cyc(1'b1);
        // random gaps between bits (0..5 idle cycles)
        repeat (40) begin
            repeat ($urandom_range(0, 5)) cyc(1'b0);
            cyc(1'b1);
        end
        // long idle with toggling data
        repeat (15) cyc(1'b0);
        // mid-group asynchronous resets after k received bits (k = 0..6)
        for (k = 0; k <= 6; k++) begin
            for (i = 0; i < k; i++) cyc(1'b1);
            @(posedge clk);
            #3 rst_n = 1'b0;             // between edges
            valid_a = $urandom; data_a = $urandom;
            #($urandom_range(1, 4)) rst_n = 1'b1;  // released before the next rising edge
            valid_a = 1'b1;              // presented while ready_a is still 0 -> not received
            repeat (14) cyc(1'b1);
            repeat (3) cyc(1'b0);
        end
        // reset asserted while valid_b is high (just after the 6th-bit edge)
        repeat (6) cyc(1'b1);
        #4 rst_n = 1'b0;
        #2 rst_n = 1'b1;
        repeat (12) cyc(1'b1);
        // reset held over several edges with valid_a toggling
        @(posedge clk); #6 rst_n = 1'b0;
        repeat (4) begin @(posedge clk); #2 valid_a = $urandom; data_a = $urandom; end
        #3 rst_n = 1'b1;
        repeat (20) cyc($urandom);
        // random traffic with occasional asynchronous resets
        repeat (2500) begin
            cyc(($urandom % 100) < 65);
            if (($urandom % 200) == 0) begin
                #($urandom_range(1, 3)) rst_n = 1'b0;
                #($urandom_range(1, 3)) rst_n = 1'b1;  // asserted and released between edges
            end
        end
        // dense full-speed tail
        repeat (40) cyc(1'b1);
        repeat (4) cyc(1'b0);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_ready_a = 0, errortime_ready_a = 0;
    int errors_valid_b = 0, errortime_valid_b = 0;
    int errors_data_b  = 0, errortime_data_b  = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n, valid_a, data_a;
    logic       ready_a_ref, ready_a_dut;
    logic       valid_b_ref, valid_b_dut;
    logic [5:0] data_b_ref,  data_b_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin
                if (errors_ready_a == 0) errortime_ready_a = $time;
                errors_ready_a++; bad = 1'b1;
            end
            if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin
                if (errors_valid_b == 0) errortime_valid_b = $time;
                errors_valid_b++; bad = 1'b1;
            end
            if (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref)) begin
                if (errors_data_b == 0) errortime_data_b = $time;
                errors_data_b++; bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", errors_data_b, errortime_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
