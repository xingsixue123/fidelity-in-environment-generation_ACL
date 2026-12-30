`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    reg  d1, d2, sel;
    wire out1_ref, out2_ref, out3_ref, out1_dut, out2_dut, out3_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    integer errors = 0, samples = 0, err_o1 = 0, err_o2 = 0, err_o3 = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(out1_ref, out1_dut, 1)) begin e = 1'b1; err_o1++; end
        if (bad_bits(out2_ref, out2_dut, 1)) begin e = 1'b1; err_o2++; end
        if (bad_bits(out3_ref, out3_dut, 1)) begin e = 1'b1; err_o3++; end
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

    // one clock cycle with the given coin / select inputs
    task automatic step(input logic a, input logic b, input logic s);
        d1 = a; d2 = b; sel = s;
        cyc(1);
    endtask

    // asynchronous reset pulse starting 'off' ns after a rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst = 1'b0;
        #(w) rst = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, k, p1, p2, ps;
    initial begin
        rst = 1'b1; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;
        #2 rst = 1'b0;                 // asynchronous assertion before the first clock edge
        cyc(3);
        // coins presented while reset is low must be ignored
        d1 = 1'b1; cyc(1); d2 = 1'b1; d1 = 1'b0; cyc(1);
        d1 = 1'b0; d2 = 1'b0;
        rst = 1'b1;
        cyc(2);

        // ---- directed, beverage 1 (3 units = 1.5 yuan) ----
        step(1,0,0); step(1,0,0); step(1,0,0); step(0,0,0); step(0,0,0);          // 3 x 0.5 -> out1 only
        step(1,0,0); step(1,0,0); step(0,1,0); step(0,0,0); step(0,0,0);          // 4 units -> out1 + out3
        step(0,1,0); step(0,1,0); step(0,0,0); step(0,0,0);                       // 4 units
        step(0,1,0); step(1,0,0); step(0,0,0); step(0,0,0);                       // 1 + 0.5 = 3 units
        step(1,0,0); step(0,1,0); step(0,1,0); step(0,0,0); step(0,0,0);          // 0.5+1 = 3 -> hit, 3rd coin lost
        step(0,1,0); step(0,0,0); step(0,0,0); step(0,0,0);                       // 2 units: no output yet
        step(1,0,0); step(0,0,0); step(0,0,0);                                    // 3 units -> out1
        // coin presented in the dispensing cycle must not be counted
        step(1,0,0); step(1,0,0); step(1,0,0); step(1,1,0); step(1,0,0); step(0,0,0); step(0,0,0); step(0,0,0);
        // d1 and d2 high together: only d1 counts
        step(1,1,0); step(1,1,0); step(1,1,0); step(0,0,0); step(0,0,0);
        step(1,1,0); step(0,0,0); step(0,1,0); step(0,0,0); step(0,0,0);
        // held coin levels count every cycle (no edge detection)
        step(1,0,0); step(1,0,0); step(1,0,0); step(1,0,0); step(1,0,0); step(1,0,0); step(0,0,0);
        step(0,1,0); step(0,1,0); step(0,1,0); step(0,1,0); step(0,0,0);

        // ---- directed, beverage 2 (5 units = 2.5 yuan) ----
        step(0,1,1); step(0,1,1); step(1,0,1); step(0,0,1); step(0,0,1);          // exactly 5 -> out2 only
        step(0,1,1); step(0,1,1); step(0,1,1); step(0,0,1); step(0,0,1);          // 6 -> out2 + out3
        step(1,0,1); step(1,0,1); step(1,0,1); step(1,0,1); step(0,0,1); step(0,0,1); step(1,0,1); step(0,0,1); step(0,0,1);   // 4 then 5
        step(0,1,1); step(0,1,1); step(0,0,1); step(0,0,1); step(0,0,1);          // 4 units: nothing, stays
        step(1,0,1); step(0,0,1); step(0,0,1);                                    // 4.5.. = 5 -> out2
        step(0,1,1); step(0,1,1); step(0,1,1); step(1,1,1); step(0,0,1); step(0,0,1);
        // ---- sel changes while an amount is stored ----
        step(0,1,1); step(0,0,1); step(0,0,0); step(0,0,0); step(0,0,0);          // 2 units, switch to bev 1 : 2<3 nothing
        step(1,0,1); step(0,0,1); step(0,0,0); step(0,0,1); step(0,0,0); step(0,0,0);   // 3 units: out1 when sel=0, none when sel=1
        step(0,1,1); step(0,1,1); step(0,0,1); step(0,0,0); step(0,0,1); step(0,0,0); step(0,0,0);   // 4 units
        step(0,1,1); step(0,1,1); step(0,1,1); step(0,0,0); step(0,0,1); step(0,0,0);               // 6 units (sel flips)
        step(0,0,0); step(0,0,0);

        // ---- asynchronous reset while outputs are active / amount stored ----
        step(1,0,0); step(1,0,0); step(1,0,0);           // amount 3 -> out1 = 1 now
        rst_pulse(3.0, 1.5);                             // reset between edges while out1 = 1
        step(0,0,0); step(0,0,0);
        step(0,1,1); step(0,1,1); step(0,1,1);           // amount 6 -> out2 + out3
        rst_pulse(1.5, 6.0);
        step(0,0,1); step(0,0,1);
        step(0,1,0); step(0,1,0);                        // amount 4
        rst_pulse(6.0, 1.0);
        step(0,0,0); step(0,0,0); step(0,0,0);           // after reset nothing is left over
        step(1,0,0); step(1,0,0); step(0,0,0); step(0,0,0);
        rst = 1'b0; cyc(2); rst = 1'b1;                  // reset covering clock edges
        step(1,0,0); step(0,0,0); step(0,0,0);

        // ---- random traffic with several coin / select densities ----
        for (n = 0; n < 8000; n = n + 1) begin
            if (n % 400 == 0) begin
                p1 = $urandom_range(5, 70); p2 = $urandom_range(5, 70); ps = $urandom_range(1, 60);
            end
            k = $urandom_range(0, 120);
            if (k == 0) begin
                case ($urandom_range(0, 3))
                    0: rst_pulse(1.5 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 3));
                    1: rst_pulse(1.0 + $urandom_range(0, 7), 6.0 + $urandom_range(0, 14));
                    2: begin rst = 1'b0; cyc(1 + $urandom_range(0, 2)); rst = 1'b1; end
                    3: rst_pulse(1.0, 2.0);
                endcase
            end else begin
                d1 = ($urandom_range(0, 99) < p1);
                d2 = ($urandom_range(0, 99) < p2);
                if ($urandom_range(0, 99) < ps) sel = ~sel;
                cyc(1);
            end
        end
        step(0,0,0); step(0,0,0); step(0,0,0);
        $finish;
    end

    final begin
        if (err_o1) $display("Hint: Output 'out1' has %0d mismatching samples.", err_o1);
        else        $display("Hint: Output 'out1' has no mismatches.");
        if (err_o2) $display("Hint: Output 'out2' has %0d mismatching samples.", err_o2);
        else        $display("Hint: Output 'out2' has no mismatches.");
        if (err_o3) $display("Hint: Output 'out3' has %0d mismatching samples.", err_o3);
        else        $display("Hint: Output 'out3' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
