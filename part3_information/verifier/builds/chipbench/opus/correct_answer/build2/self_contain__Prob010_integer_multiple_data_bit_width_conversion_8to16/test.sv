`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic         rst_n, valid_in;
    logic [7:0]   data_in;
    wire          valid_out_ref, valid_out_dut;
    wire [15:0]   data_out_ref, data_out_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_dut), .data_out(data_out_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_valid_out = 0, errt_valid_out = 0;
    int err_data_out = 0, errt_data_out = 0;

    task automatic check();
        logic bad;
        bad = 1'b0;
        samples++;
        if (valid_out_ref !== valid_out_dut) begin
            bad = 1'b1; if (err_valid_out == 0) errt_valid_out = $time; err_valid_out++;
        end
        if (data_out_ref !== data_out_dut) begin
            bad = 1'b1; if (err_data_out == 0) errt_data_out = $time; err_data_out++;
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

    function automatic logic [7:0] rnd8();
        return 8'($urandom);
    endfunction

    // n cycles, valid_in with probability pct %; data changes every cycle
    task automatic drive(input int n, input int pct);
        repeat (n) begin
            valid_in = ($urandom_range(0, 99) < pct);
            data_in  = rnd8();
            @(negedge clk);
        end
    endtask

    task automatic words(input int k);
        repeat (k) begin valid_in = 1'b1; data_in = rnd8(); @(negedge clk); end
    endtask

    int seed = 1010;

    initial begin
        void'($urandom(seed));
        rst_n = 1'b1; valid_in = 1'b0; data_in = 8'd0;
        #1 rst_n = 1'b0;                          // asynchronous reset from the start
        @(negedge clk); valid_in = 1'b1; data_in = rnd8();   // ignored during reset
        @(negedge clk);
        rst_n = 1'b1; valid_in = 1'b0;
        @(negedge clk);
        words(30);                                // 15 pairs back-to-back
        drive(2, 0);
        // gaps between / inside pairs
        words(1); drive(1, 0); words(1); drive(2, 0); words(1); drive(3, 0); words(1); drive(1, 0);
        words(2); drive(1, 0); words(3); drive(5, 0); words(1); drive(1, 0);
        words(1); drive(1, 0); words(1); drive(1, 0); words(1); words(3);
        drive(400, 50);
        drive(300, 85);
        drive(300, 20);
        words(40);
        // asynchronous resets with a pending first byte / after complete pairs (k inputs after the previous reset)
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); @(negedge clk); rst_n = 1'b1;
        for (int k = 1; k <= 9; k++) begin
            words(k); valid_in = 1'b0;            // exactly k inputs since the last reset
            if (k % 4 == 2) drive(2, 0);
            @(posedge clk); #2 rst_n = 1'b0;
            @(negedge clk); valid_in = $urandom_range(0, 1); data_in = rnd8();
            @(negedge clk); rst_n = 1'b1; valid_in = (k % 2); data_in = rnd8();
            @(negedge clk);
            if (k % 2) words(6 + k); else begin words(k); valid_in = 1'b0; end
            if (k % 2 == 0) begin
                @(posedge clk); #2 rst_n = 1'b0;
                @(negedge clk); @(negedge clk); rst_n = 1'b1;
            end
        end
        drive(30, 70);
        // reset while valid_out is high (asserted at the negedge)
        for (int k = 0; k < 20 && valid_out_ref !== 1'b1; k++) words(1);
        #2 rst_n = 1'b0;
        @(negedge clk); valid_in = 1'b0;
        @(negedge clk); rst_n = 1'b1;
        words(33);
        drive(40, 60);
        // short reset pulses not covering any clock edge
        words(10);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        @(negedge clk);
        words(17);
        drive(50, 50);
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
        @(negedge clk);
        drive(200, 65);
        words(32);
        drive(4, 0);
        #1 $finish;
    end

    final begin
        if (err_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", err_valid_out, errt_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_data_out, errt_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
