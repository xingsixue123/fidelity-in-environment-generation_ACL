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
    reg valid_in;
    reg [7:0] data_in;
    wire valid_out_ref;
    wire valid_out_dut;
    wire [15:0] data_out_ref;
    wire [15:0] data_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));

    integer errors = 0, samples = 0;
    integer err_valid_out = 0;
    integer err_data_out = 0;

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
        if (bad_bits(valid_out_ref, valid_out_dut, 1)) begin e = 1'b1; err_valid_out++; end
        if (bad_bits(data_out_ref, data_out_dut, 16)) begin e = 1'b1; err_data_out++; end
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
    task automatic rseg(input int n, input int pv, input int rr);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                valid_in = (rnd(0) % 100) < pv;
                data_in  = rnd(0);
                if (rr != 0 && rnd(0) % rr == 0) rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24));
                else cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        valid_in = 1'd0;
        data_in = 8'd0;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;

        cyc(2);
        valid_in = 1'b1;
        data_in = 8'hA5; cyc(1); data_in = 8'h3C; cyc(1);
        data_in = 8'h12; cyc(1); data_in = 8'hF0; cyc(1);
        data_in = 8'h00; cyc(1); data_in = 8'hFF; cyc(1);
        valid_in = 1'b0; cyc(3);
        rseg(200, 100, 0);
        valid_in = 1'b0; cyc(3);
        rseg(600, 50, 0);
        rseg(600, 85, 0);
        rseg(600, 15, 0);
        // one input, long pause, second input
        valid_in = 1'b1; data_in = 8'h81; cyc(1); valid_in = 1'b0; data_in = 8'h77; cyc(9);
        valid_in = 1'b1; data_in = 8'h42; cyc(1); valid_in = 1'b0; cyc(5);
        // asynchronous reset while a first byte is pending: it is discarded
        for (k = 0; k < 4; k = k + 1) begin
            valid_in = 1'b1; data_in = 8'h10 + k; cyc(1); valid_in = 1'b0;
            if (k % 2) rst_pulse(2.0, 3.0); else rst_pulse(3.3, 14.0);
            valid_in = 1'b1; data_in = 8'h20 + k; cyc(1);
            data_in = 8'h30 + k; cyc(1);
            data_in = 8'h40 + k; cyc(1);
            valid_in = 1'b0; cyc(3);
        end
        // reset while valid_out is high
        valid_in = 1'b1; data_in = 8'h5A; cyc(1); data_in = 8'hC3; cyc(1);
        valid_in = 1'b0;
        rst_pulse(2.0, 3.0);
        rseg(20, 100, 0);
        rst_pulse(2.0, 33.0);
        rseg(20, 100, 0);
        valid_in = 1'b1; data_in = 8'hFF;
        rst_pulse(2.0, 33.0);
        cyc(10);
        rseg(3000, 70, 100);
        rseg(3000, 100, 200);
        rseg(2000, 30, 150);
        valid_in = 1'b0; cyc(6);

        $finish;
    end

    final begin
        if (err_valid_out) $display("Hint: Output 'valid_out' has %0d mismatching samples.", err_valid_out); else $display("Hint: Output 'valid_out' has no mismatches.");
        if (err_data_out) $display("Hint: Output 'data_out' has %0d mismatching samples.", err_data_out); else $display("Hint: Output 'data_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
