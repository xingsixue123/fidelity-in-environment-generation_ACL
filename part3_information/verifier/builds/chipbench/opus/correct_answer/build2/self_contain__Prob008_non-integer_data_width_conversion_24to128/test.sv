`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic         rst_n, valid_in;
    logic [23:0]  data_in;
    wire          valid_out_ref, valid_out_dut;
    wire [127:0]  data_out_ref, data_out_dut;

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

    function automatic logic [23:0] rnd24();
        return {$urandom} & 24'hFFFFFF;
    endfunction

    // n cycles, valid_in with probability pct %; data changes every cycle
    task automatic drive(input int n, input int pct);
        repeat (n) begin
            valid_in = ($urandom_range(0, 99) < pct);
            data_in  = rnd24();
            @(negedge clk);
        end
    endtask

    task automatic words(input int k);
        repeat (k) begin valid_in = 1'b1; data_in = rnd24(); @(negedge clk); end
    endtask

    int seed = 8008;

    initial begin
        void'($urandom(seed));
        rst_n = 1'b1; valid_in = 1'b0; data_in = 24'd0;
        #1 rst_n = 1'b0;                          // asynchronous reset from the start
        @(negedge clk); valid_in = 1'b1; data_in = rnd24();   // ignored during reset
        @(negedge clk);
        rst_n = 1'b1; valid_in = 1'b0;
        @(negedge clk);
        words(48);                                // 3 full 16-input cycles back-to-back
        drive(2, 0);
        // gap before / after each output-producing input
        words(5); drive(2, 0); words(1); drive(3, 0);
        words(4); drive(1, 0); words(1); drive(1, 0); words(1);
        words(3); drive(4, 0); words(1); drive(2, 0);
        drive(400, 50);
        drive(300, 85);
        drive(300, 20);
        words(40);
        // asynchronous resets after exactly k inputs since the previous reset (all phases of the 16-input cycle)
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); @(negedge clk); rst_n = 1'b1;
        valid_in = 1'b1; data_in = rnd24();       // first input right at release
        @(negedge clk);
        for (int i = 0; i < 18; i++) begin
            int k;
            case (i)
                0: k = 1;   1: k = 2;   2: k = 4;   3: k = 5;   4: k = 6;   5: k = 7;
                6: k = 9;   7: k = 10;  8: k = 11;  9: k = 12;  10: k = 14; 11: k = 15;
                12: k = 16; 13: k = 17; 14: k = 3;  15: k = 13; 16: k = 22; default: k = 27;
            endcase
            words(k - 1); valid_in = 1'b0;
            if (i % 3 == 1) drive(2, 0);
            @(posedge clk); #2 rst_n = 1'b0;
            @(negedge clk); valid_in = $urandom_range(0, 1); data_in = rnd24();
            @(negedge clk); rst_n = 1'b1; valid_in = 1'b1; data_in = rnd24();
            @(negedge clk);
        end
        drive(60, 70);
        // reset while valid_out is high (asserted at the negedge)
        for (int k = 0; k < 20 && valid_out_ref !== 1'b1; k++) words(1);
        #2 rst_n = 1'b0;
        @(negedge clk); valid_in = 1'b0;
        @(negedge clk); rst_n = 1'b1;
        words(33);
        drive(40, 60);
        // short reset pulses not covering any clock edge
        words(9);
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
