`timescale 1ns/1ps

// Testbench skeleton: clk_in rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    wire out_ref, out_dut;

    RefModule ref_i (.clk_in(clk), .rst(rst), .clk_out(out_ref));
    TopModule dut_i (.clk_in(clk), .rst(rst), .clk_out(out_dut));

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

    // asynchronous reset pulse starting 'off' ns after a rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns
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
        cyc(87 * 24 + 20);             // 24 full 87-cycle patterns without interruption (a pattern length that is off by one drifts and shows up after 8 patterns)
        // reset at many positions inside the 87-cycle pattern (8-regions, 9-regions and the boundaries), then run on
        for (n = 0; n < 40; n = n + 1) begin
            cyc(((n * 7) % 90) + 1);
            case (n % 4)
                0: rst_pulse(1.5 + (n % 7), 1.0 + (n % 3));
                1: rst_pulse(2.5, 2.5 + (n % 5));
                2: rst_pulse(6.5, 1.0 + (n % 3));
                3: rst_pulse(1.5, 8.5 + (n % 3));
            endcase
            cyc(100);
        end
        // boundaries explicitly: reset just before / after the 23/24 and 86/87 switching points
        for (n = 20; n < 28; n = n + 1) begin
            rst_pulse(2.5, 1.0); cyc(n); rst_pulse(3.5, 2.0); cyc(60);
        end
        for (n = 82; n < 92; n = n + 1) begin
            rst_pulse(2.5, 1.0); cyc(n); rst_pulse(3.5, 2.0); cyc(100);
        end
        // reset held across clock edges, released at different phases of the clock
        cyc(50); rst = 1'b0; cyc(1); rst = 1'b1; cyc(100);
        cyc(60); rst = 1'b0; cyc(5); rst = 1'b1; cyc(100);
        cyc(5); #2 rst = 1'b0; #3 ; @(posedge clk); #7.5 rst = 1'b1; cyc(100);
        cyc(1); #2 rst = 1'b0; #3 ; @(posedge clk); #3.5 rst = 1'b1; cyc(100);
        // random
        for (n = 0; n < 300; n = n + 1) begin
            cyc($urandom_range(1, 200));
            k = $urandom_range(0, 3);
            if (k == 0)      rst_pulse(1.5 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 4));
            else if (k == 1) rst_pulse(1.5 + $urandom_range(0, 7), 8.5 + $urandom_range(0, 14));
            else if (k == 2) begin rst = 1'b0; cyc(1 + $urandom_range(0, 2)); rst = 1'b1; end
        end
        cyc(400);
        $finish;
    end

    final begin
        if (err_o) $display("Hint: Output 'clk_out' has %0d mismatching samples.", err_o);
        else       $display("Hint: Output 'clk_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
