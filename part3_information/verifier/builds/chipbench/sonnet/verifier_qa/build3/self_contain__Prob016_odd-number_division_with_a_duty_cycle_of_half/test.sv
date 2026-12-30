`timescale 1ns/1ps

// Testbench skeleton: clk_in rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample), so
// both the rising-edge and the falling-edge updates of the divided clock are covered.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    wire out_ref, out_dut;

    RefModule ref_i (.clk_in(clk), .rst(rst), .clk_out7(out_ref));
    TopModule dut_i (.clk_in(clk), .rst(rst), .clk_out7(out_dut));

    integer errors = 0, samples = 0, err_o = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(out_ref, out_dut, 1)) begin e = 1'b1; err_o++; end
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

    // asynchronous reset pulse starting 'off' ns after a rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns.
    // (off + w must not coincide with a clock edge: callers use fractional .25/.75 values)
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst = 1'b0;
        #(w) rst = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, k;
    initial begin
        rst = 1'b1;
        #2 rst = 1'b0;                 // asynchronous assertion before the first clock edge
        cyc(3);
        rst = 1'b1;                    // released 1 ns after a rising edge
        cyc(70);                       // 10 full output periods
        // reset between edges, release at several offsets, asserted at every phase of the 7-cycle counter
        for (n = 0; n < 28; n = n + 1) begin
            cyc(n % 14 + 1);
            case (n % 4)
                0: rst_pulse(1.25 + (n % 7), 0.5);
                1: rst_pulse(2.25, 1.5 + (n % 5));
                2: rst_pulse(6.25, 0.5 + (n % 3));
                3: rst_pulse(1.25, 7.5 + (n % 3));
            endcase
            cyc(16);
        end
        // reset held over several clock edges, released at different phases of the clock
        cyc(4); rst = 1'b0; cyc(1); rst = 1'b1; cyc(30);
        cyc(2); rst = 1'b0; cyc(5); rst = 1'b1; cyc(30);
        cyc(5); #2 rst = 1'b0; #3 ; @(posedge clk); #7.25 rst = 1'b1; cyc(30);   // released in the second half of a cycle
        cyc(1); #2 rst = 1'b0; #3 ; @(posedge clk); #3.25 rst = 1'b1; cyc(30);   // released in the first half
        // reset asserted while the output is high / low
        for (n = 0; n < 14; n = n + 1) begin
            cyc(30 + n);
            #(0.25) rst = 1'b0; #1.5 rst = 1'b1; @(posedge clk); #1;
        end
        cyc(21);
        // random
        for (n = 0; n < 400; n = n + 1) begin
            cyc($urandom_range(1, 30));
            k = $urandom_range(0, 3);
            if (k == 0)      rst_pulse(1.25 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 4));
            else if (k == 1) rst_pulse(1.25 + $urandom_range(0, 7), 8.5 + $urandom_range(0, 14));
            else if (k == 2) begin rst = 1'b0; cyc(1 + $urandom_range(0, 2)); rst = 1'b1; end
        end
        cyc(100);
        $finish;
    end

    final begin
        if (err_o) $display("Hint: Output 'clk_out7' has %0d mismatching samples.", err_o);
        else       $display("Hint: Output 'clk_out7' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
