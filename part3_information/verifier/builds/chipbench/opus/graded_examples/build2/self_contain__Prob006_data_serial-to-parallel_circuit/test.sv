`timescale 1 ps/1 ps

// Serial-to-parallel (6 bits, first bit -> data_b[0]); valid/ready input side,
// valid-only output side. Clock period 10; inputs change right after posedges;
// ready_a, valid_b and data_b are compared at every negedge, 1 time unit before every posedge, and right after
// asynchronous reset assertions (reset is asynchronous: mid-cycle assertions and
// short pulses without clock edge, also in the middle of a word).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, valid_a, data_a;
    wire  ready_a_ref, ready_a_dut, valid_b_ref, valid_b_dut;
    wire  [5:0] data_b_ref, data_b_dut;

    int errors = 0, errortime = 0, samples = 0;
    int e_r = 0, et_r = 0, e_v = 0, et_v = 0, e_d = 0, et_d = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    wire [7:0] r_all = {ready_a_ref, valid_b_ref, data_b_ref};
    wire [7:0] d_all = {ready_a_dut, valid_b_dut, data_b_dut};

    task automatic sample();
        samples++;
        if (r_all !== (r_all ^ d_all ^ r_all)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin if (e_r == 0) et_r = $time; e_r++; end
        if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin if (e_v == 0) et_v = $time; e_v++; end
        if (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref)) begin if (e_d == 0) et_d = $time; e_d++; end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    task automatic cyc(input logic v, input logic d);
        valid_a <= v; data_a <= d;
        @(posedge clk);
    endtask

    // nbits valid bits of w (LSB first) with random gaps of up to maxgap invalid cycles
    task automatic word(input [5:0] w, input int nbits, input int maxgap);
        for (int i = 0; i < nbits; i++) begin
            repeat ($urandom_range(0, maxgap)) cyc(0, $urandom);
            cyc(1, w[i]);
        end
    endtask

    task automatic long_reset(input int cycles);
        #2 rst_n = 0;
        #1 sample();
        valid_a <= $urandom; data_a <= $urandom;
        repeat (cycles) @(posedge clk);
        if ($urandom_range(0, 1)) begin
            rst_n <= 1;                       // released right after a posedge
        end else begin
            @(negedge clk); #2 rst_n = 1;     // released mid-cycle
            #1 sample();
            @(posedge clk);
        end
    endtask

    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #1 sample(); #1 rst_n = 1;
        valid_a <= $urandom; data_a <= $urandom;   // presented while ready_a is 0: ignored
        @(posedge clk);
    endtask

    initial begin
        rst_n = 0; valid_a = 0; data_a = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // first cycle after release: ready_a still 0, the bit must be ignored
        cyc(1, 1);
        word(6'b101100, 6, 0); word(6'b010011, 6, 0); word(6'b111111, 6, 0); word(6'b000000, 6, 0);
        cyc(0, 1); cyc(0, 0);
        word(6'b100001, 6, 2); word(6'b011110, 6, 1); cyc(0, 1);
        for (int k = 0; k < 6; k++) word(6'b1 << k, 6, 0);
        // resets in the middle of a word (partial word discarded)
        word(6'b110101, 3, 0); long_reset(2); cyc(1, 0); word(6'b001011, 6, 0);
        word(6'b111111, 5, 1); pulse_reset(); word(6'b000001, 6, 0); word(6'b100000, 6, 0);
        word(6'b101010, 6, 0); pulse_reset(); word(6'b010101, 6, 0);           // pulse during valid_b
        word(6'b111000, 6, 0); long_reset(1); word(6'b000111, 6, 0);
        // random traffic
        for (int n = 0; n < 500; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 40) word($urandom, 6, 0);
            else if (r < 70) word($urandom, 6, $urandom_range(1, 3));
            else if (r < 90) repeat ($urandom_range(1, 8)) cyc($urandom, $urandom);
            else if (r < 95) begin word($urandom, $urandom_range(0, 5), 1); pulse_reset(); end
            else begin word($urandom, $urandom_range(0, 5), 1); long_reset($urandom_range(1, 3)); end
        end
        repeat (4) cyc(0, 0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (e_r) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", e_r, et_r);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (e_v) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", e_v, et_v);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (e_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", e_d, et_d);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
