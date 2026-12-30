`timescale 1ns/1ps

// Testbench skeleton:
//  * clk rising edges at 5, 15, 25 ... ns (period 10 ns).
//  * stimulus is applied 1 ns after a rising edge (asynchronous resets also at other offsets).
//  * outputs are compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (right after the edge,
//    after the stimulus change, after the falling edge, just before the next rising edge).
//    A reference bit that is X matches anything; otherwise the DUT bit must be identical (===).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg valid_a;
    reg data_a;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [5:0] data_b_ref;
    wire [5:0] data_b_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    integer errors = 0, samples = 0;
    integer err_ready_a = 0;
    integer err_valid_b = 0;
    integer err_data_b = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        if (^r !== 1'bx) bad_bits = (r !== d);      // fast path: reference has no X/Z bit
        else
            for (int i = 0; i < w; i++)
                if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(ready_a_ref, ready_a_dut, 1)) begin e = 1'b1; err_ready_a++; end
        if (bad_bits(valid_b_ref, valid_b_dut, 1)) begin e = 1'b1; err_valid_b++; end
        if (bad_bits(data_b_ref, data_b_dut, 6)) begin e = 1'b1; err_data_b++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // reset was asserted at 2 ns (asynchronously): the reset values must be visible before the first clock edge
    initial begin #4.5; check(); end

    // ---------------- helpers ----------------
    reg [31:0] rs = 32'h1BADC0DE;
    function automatic [31:0] rnd(input int unused);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // asynchronous reset pulse: start d ns after the current time, hold h ns, then re-synchronise to clk+1
    task automatic rst_pulse(input real d, input real h);
        begin
            #(d); rst_n = 1'b0;
            #(h); rst_n = 1'b1;
            @(posedge clk); #1;
        end
    endtask

    integer k, j;
    reg [31:0] r;
    task automatic put(input v, input d);
        begin
            valid_a = v; data_a = d;
            cyc(1);
        end
    endtask
    // n cycles with valid_a high with probability pv percent, random data, 1/rr chance of a reset pulse per cycle
    task automatic rseg(input int n, input int pv, input int rr);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                valid_a = (rnd(0) % 100) < pv;
                data_a  = rnd(0);
                if (rr != 0 && rnd(0) % rr == 0) rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24));
                else cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        valid_a = 1'd0;
        data_a = 1'd0;

        // valid_a / data_a already high when reset is released: the first edge after release is not received
        valid_a = 1'b1; data_a = 1'b1;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;
        cyc(1);
        data_a = 1'b0; cyc(1);
        data_a = 1'b1; cyc(1);
        data_a = 1'b1; cyc(1);
        data_a = 1'b0; cyc(1);
        data_a = 1'b0; cyc(1);
        data_a = 1'b1; cyc(1);
        data_a = 1'b0; cyc(7);
        valid_a = 1'b0; cyc(3);
        // continuous words
        rseg(150, 100, 0);
        rseg(20, 0, 0);
        // fixed words: 000001 (LSB first), 100000, 111111, 000000, 010101
        for (k = 0; k < 6; k = k + 1) put(1'b1, (k == 0));
        for (k = 0; k < 6; k = k + 1) put(1'b1, (k == 5));
        for (k = 0; k < 6; k = k + 1) put(1'b1, 1'b1);
        for (k = 0; k < 6; k = k + 1) put(1'b1, 1'b0);
        for (k = 0; k < 6; k = k + 1) put(1'b1, (k % 2) == 1);
        put(1'b0, 1'b1); put(1'b0, 1'b0);
        // gaps
        rseg(600, 50, 0);
        rseg(300, 80, 0);
        rseg(300, 20, 0);
        // asynchronous reset in the middle of a word, with valid_a held high across the release
        for (k = 1; k <= 6; k = k + 1) begin
            valid_a = 1'b1;
            for (j = 0; j < k; j = j + 1) put(1'b1, rnd(0));
            if (k % 2) rst_pulse(2.0, 3.0); else rst_pulse(3.3, 12.0);
            rseg(14, 100, 0);
            put(1'b0, 1'b0);
        end
        // reset while valid_b is high (right after the sixth bit) and while it is low
        for (j = 0; j < 6; j = j + 1) put(1'b1, 1'b1);
        valid_a = 1'b0;
        rst_pulse(2.0, 3.0);
        rseg(20, 100, 0);
        for (j = 0; j < 6; j = j + 1) put(1'b1, 1'b1);
        valid_a = 1'b0; cyc(1);
        rst_pulse(2.0, 3.0);
        rseg(20, 100, 0);
        // reset held for several clock edges
        rst_pulse(2.0, 33.0);
        rseg(30, 100, 0);
        // random with resets
        rseg(1500, 70, 50);
        rseg(1500, 100, 90);
        rseg(1500, 40, 70);
        cyc(8);

        $finish;
    end

    final begin
        if (err_ready_a) $display("Hint: Output 'ready_a' has %0d mismatching samples.", err_ready_a); else $display("Hint: Output 'ready_a' has no mismatches.");
        if (err_valid_b) $display("Hint: Output 'valid_b' has %0d mismatching samples.", err_valid_b); else $display("Hint: Output 'valid_b' has no mismatches.");
        if (err_data_b) $display("Hint: Output 'data_b' has %0d mismatching samples.", err_data_b); else $display("Hint: Output 'data_b' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
