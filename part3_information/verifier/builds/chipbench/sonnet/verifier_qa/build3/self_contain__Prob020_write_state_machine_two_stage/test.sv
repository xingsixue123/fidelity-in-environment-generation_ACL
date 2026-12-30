`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    reg  data;
    wire flag_ref, flag_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    integer errors = 0, samples = 0, err_flag = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(flag_ref, flag_dut, 1)) begin e = 1'b1; err_flag++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    task automatic send(input logic [63:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) begin
            data = v[i];
            cyc(1);
        end
    endtask

    // asynchronous reset pulse starting 'off' ns after a rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst = 1'b0;
        #(w) rst = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, k, pct;
    initial begin
        rst = 1'b1; data = 1'b0;
        #2 rst = 1'b0;                 // asynchronous assertion before the first clock edge
        cyc(3);
        rst = 1'b1;
        cyc(2);
        // directed: walk the full chain
        send(64'b0000, 4);
        send(64'b1111, 4);              // S0->S1->S2->S3->S4
        send(64'b0, 2);                 // S4 --0--> S0
        send(64'b11111, 5);             // reach S4, then 1 -> S1
        send(64'b0000, 4);              // S1 stays on 0
        send(64'b1, 1); send(64'b000, 3); send(64'b1, 1); send(64'b0, 3); send(64'b1, 1); send(64'b0, 3); send(64'b1, 1);   // stays in S4 only for one cycle
        send(64'b0, 2);
        send(64'b1111, 4);              // S4
        cyc(1);                         // data still 0 -> S0
        send(64'b11111111, 8);          // loop S4->S1->S2->S3->S4
        send(64'b1010101010101010, 16);
        send(64'b0, 3);
        // async reset while in S4 (flag high) at different offsets
        send(64'b1111, 4);
        rst_pulse(3.0, 1.5);
        send(64'b1111, 4);
        rst_pulse(1.2, 6.0);            // reset for 6 ns starting right after the edge
        send(64'b1111, 4);
        rst_pulse(8.0, 1.0);
        send(64'b111, 3);               // S3
        rst_pulse(4.0, 0.5);            // reset in S3 -> S0
        send(64'b1, 1); send(64'b0, 3); // a single 1 after reset must not reach S4
        send(64'b111, 3);
        rst = 1'b0; cyc(2); rst = 1'b1; // reset covering edges
        send(64'b1111, 4); send(64'b0, 2);
        // random with several densities and resets
        for (n = 0; n < 6000; n = n + 1) begin
            if (n % 500 == 0) pct = $urandom_range(20, 95);
            k = $urandom_range(0, 40);
            if (k == 0) begin
                case ($urandom_range(0, 3))
                    0: rst_pulse(1.5 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 3));
                    1: rst_pulse(1.0 + $urandom_range(0, 7), 6.0 + $urandom_range(0, 14));
                    2: begin rst = 1'b0; cyc(1 + $urandom_range(0, 2)); rst = 1'b1; end
                    3: rst_pulse(1.0, 2.0);
                endcase
            end else begin
                data = ($urandom_range(0, 99) < pct);
                cyc(1);
            end
        end
        send(64'b0, 3);
        $finish;
    end

    final begin
        if (err_flag) $display("Hint: Output 'flag' has %0d mismatching samples.", err_flag);
        else          $display("Hint: Output 'flag' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
