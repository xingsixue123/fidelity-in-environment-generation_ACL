`timescale 1ns/1ps

// Testbench skeleton: clk_fast = tb clk (period 10 ns, rising edges at 5,15,...); stimulus applied 1 ns after a
// fast rising edge; outputs compared at +0.5, +2, +5.5 and +9.5 ns after every fast rising edge (each = 1 sample).
// Three independent reference/design pairs run with three clk_slow phases (period 100 ns = 10x slower): pair A has its
// rising edges 5 ns after fast rising edges, pair B 3.3 ns after them, pair C 7.3 ns after them (the second half of the
// fast period, so a flag toggled by the falling fast edge would be seen at a different slow edge); never coincident
// with a fast rising edge or a sample.
module tb;
    reg clk = 1'b0;                 // clk_fast
    always #5 clk = ~clk;

    reg clk_slow_a = 1'b0;          // rising edges at 10, 110, 210 ... (5 ns after fast rising edges)
    initial begin
        #10;
        forever begin clk_slow_a = 1'b1; #50; clk_slow_a = 1'b0; #50; end
    end
    reg clk_slow_b = 1'b0;          // rising edges at 18.3, 118.3 ... (3.3 ns after fast rising edges)
    initial begin
        #18.3;
        forever begin clk_slow_b = 1'b1; #50; clk_slow_b = 1'b0; #50; end
    end

    reg clk_slow_c = 1'b0;          // rising edges at 12.3, 112.3 ... (7.3 ns after fast rising edges)
    initial begin
        #12.3;
        forever begin clk_slow_c = 1'b1; #50; clk_slow_c = 1'b0; #50; end
    end

    reg  rst_n;
    reg  data_in;
    wire out_ref_a, out_dut_a, out_ref_b, out_dut_b, out_ref_c, out_dut_c;

    RefModule ref_a (.clk_fast(clk), .clk_slow(clk_slow_a), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref_a));
    TopModule dut_a (.clk_fast(clk), .clk_slow(clk_slow_a), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut_a));
    RefModule ref_b (.clk_fast(clk), .clk_slow(clk_slow_b), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref_b));
    TopModule dut_b (.clk_fast(clk), .clk_slow(clk_slow_b), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut_b));
    RefModule ref_c (.clk_fast(clk), .clk_slow(clk_slow_c), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref_c));
    TopModule dut_c (.clk_fast(clk), .clk_slow(clk_slow_c), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut_c));

    integer errors = 0, samples = 0, err_a = 0, err_b = 0, err_c = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(out_ref_a, out_dut_a, 1)) begin e = 1'b1; err_a++; end
        if (bad_bits(out_ref_b, out_dut_b, 1)) begin e = 1'b1; err_b++; end
        if (bad_bits(out_ref_c, out_dut_c, 1)) begin e = 1'b1; err_c++; end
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

    // data_in high for w consecutive fast cycles, then low
    task automatic pulse(input int w);
        data_in = 1'b1; cyc(w); data_in = 1'b0;
    endtask

    // asynchronous reset pulse starting 'off' ns after a fast rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst_n = 1'b0;
        #(w) rst_n = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, k, gap;
    initial begin
        rst_n = 1'b1; data_in = 1'b0;
        #2 rst_n = 1'b0;               // asynchronous assertion before the first clock edge
        cyc(2);
        // data_in high while reset is active must not do anything
        data_in = 1'b1; cyc(3); data_in = 1'b0;
        cyc(2);
        rst_n = 1'b1;
        cyc(40);

        // single-fast-cycle pulses, spaced by 61..79 fast cycles so every alignment of the fast edge vs the slow clock occurs
        for (n = 0; n < 40; n = n + 1) begin
            pulse(1);
            cyc(61 + n % 19);
        end
        // pulse in the very first cycle after the reset release
        rst_pulse(2.0, 3.0);
        pulse(1); cyc(90);
        rst_pulse(2.0, 3.0);
        data_in = 1'b1; rst_n = 1'b1; cyc(1); data_in = 1'b0; cyc(90);     // data_in already high when reset ends
        // data_in held for several fast cycles (sampled as a level: it toggles the flag at every such edge)
        for (n = 0; n < 12; n = n + 1) begin
            pulse(2 + (n % 5));
            cyc(75 + n);
        end
        // reset in the middle of the synchronisation (every fast-cycle distance from the pulse), between edges
        for (n = 0; n < 40; n = n + 1) begin
            pulse(1);
            cyc(n);
            case (n % 3)
                0: rst_pulse(2.0, 1.5);
                1: rst_pulse(4.0, 3.5);
                2: rst_pulse(1.25, 0.5);
            endcase
            cyc(80);
        end
        // reset held over several edges while the output pulse is active
        for (n = 0; n < 12; n = n + 1) begin
            pulse(1);
            cyc(14 + n * 4);
            rst_n = 1'b0; cyc(1 + n % 3); rst_n = 1'b1;
            cyc(80);
        end
        // random traffic: random gaps, random widths (mostly 1), random resets
        for (n = 0; n < 300; n = n + 1) begin
            k = $urandom_range(0, 9);
            pulse(k == 0 ? 2 : 1);
            gap = $urandom_range(61, 85);
            cyc(gap);
            if ($urandom_range(0, 9) == 0) begin
                pulse(1); cyc($urandom_range(0, 40));
                rst_pulse(1.25 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 4));
                cyc(80);
            end
        end
        cyc(100);
        $finish;
    end

    final begin
        if (err_a) $display("Hint: Output 'data_out' (slow clock phase A) has %0d mismatching samples.", err_a);
        else       $display("Hint: Output 'data_out' (slow clock phase A) has no mismatches.");
        if (err_b) $display("Hint: Output 'data_out' (slow clock phase B) has %0d mismatching samples.", err_b);
        else       $display("Hint: Output 'data_out' (slow clock phase B) has no mismatches.");
        if (err_c) $display("Hint: Output 'data_out' (slow clock phase C) has %0d mismatching samples.", err_c);
        else       $display("Hint: Output 'data_out' (slow clock phase C) has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
