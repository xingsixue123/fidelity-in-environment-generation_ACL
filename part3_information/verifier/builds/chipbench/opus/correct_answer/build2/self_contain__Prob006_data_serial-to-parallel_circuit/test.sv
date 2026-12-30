`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, valid_a, data_a;
    wire       ready_a_ref, ready_a_dut, valid_b_ref, valid_b_dut;
    wire [5:0] data_b_ref, data_b_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_ready_a = 0, errt_ready_a = 0;
    int err_valid_b = 0, errt_valid_b = 0;
    int err_data_b = 0, errt_data_b = 0;

    task automatic check();
        logic bad;
        bad = 1'b0;
        samples++;
        if (ready_a_ref !== ready_a_dut) begin
            bad = 1'b1; if (err_ready_a == 0) errt_ready_a = $time; err_ready_a++;
        end
        if (valid_b_ref !== valid_b_dut) begin
            bad = 1'b1; if (err_valid_b == 0) errt_valid_b = $time; err_valid_b++;
        end
        if (data_b_ref !== data_b_dut) begin
            bad = 1'b1; if (err_data_b == 0) errt_data_b = $time; err_data_b++;
        end
        if (bad) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    // n cycles of random input with valid_a probability pct (%), changing after each negedge
    task automatic drive(input int n, input int pct);
        repeat (n) begin
            valid_a = ($urandom_range(0, 99) < pct);
            data_a  = $urandom_range(0, 1);
            @(negedge clk);
        end
    endtask

    // send exactly k valid bits back-to-back
    task automatic bits(input int k);
        repeat (k) begin
            valid_a = 1'b1;
            data_a  = $urandom_range(0, 1);
            @(negedge clk);
        end
    endtask

    int seed = 6006;

    initial begin
        void'($urandom(seed));
        rst_n = 1'b1; valid_a = 1'b0; data_a = 1'b0;
        #1 rst_n = 1'b0;                          // asynchronous reset from the start
        @(negedge clk);
        valid_a = 1'b1; data_a = 1'b1;            // inputs active during reset: must be ignored
        @(negedge clk);
        rst_n = 1'b1;                             // release with valid_a high: the first edge
        data_a = 1'b1;                            // after release has ready_a=0 -> bit not received
        @(negedge clk);
        bits(60);                                 // 10 words back-to-back
        drive(1, 0);
        bits(6); drive(3, 0); bits(6); drive(1, 0);
        drive(300, 50);
        drive(200, 20);
        drive(200, 90);
        drive(150, 100);
        // gaps inside a word at every position
        for (int p = 1; p < 6; p++) begin
            bits(p); drive($urandom_range(1, 4), 0); bits(6 - p);
            drive(p % 3, 0);
        end

        // asynchronous reset in the middle of a partially received word
        drive(37, 70);
        bits(3);
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); valid_a = 1'b1; data_a = 1'b0;
        @(negedge clk); rst_n = 1'b1;             // released with valid_a high
        drive(1, 100);
        bits(24);
        drive(100, 60);

        // asynchronous reset in the cycle in which valid_b is high (asserted at the negedge)
        drive(1, 0);
        for (int k = 0; k < 8 && valid_b_ref !== 1'b1; k++) bits(1);
        #2 rst_n = 1'b0;
        @(negedge clk); valid_a = 1'b0;
        @(negedge clk); @(negedge clk); rst_n = 1'b1;
        drive(2, 0);
        bits(12);
        drive(80, 50);

        // short reset pulse (no clock edge inside) after 4 received bits
        drive(1, 0); bits(4);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        @(negedge clk);
        bits(18);
        drive(60, 50);
        bits(2);
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
        @(negedge clk);
        drive(1, 0);
        bits(13);
        // reset released while valid_a is low, then bits after a pause
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); valid_a = 1'b0;
        @(negedge clk); rst_n = 1'b1;
        drive(3, 0);
        drive(250, 65);
        bits(30);
        drive(5, 0);
        #1 $finish;
    end

    final begin
        if (err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", err_ready_a, errt_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", err_valid_b, errt_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (err_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", err_data_b, errt_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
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
