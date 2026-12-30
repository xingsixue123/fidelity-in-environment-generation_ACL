`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n, mode;
    wire [3:0] number_ref, number_dut;
    wire       zero_ref, zero_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    integer errors = 0, samples = 0, err_number = 0, err_zero = 0;
    integer seed = 32'h5eed0028;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(number_ref, number_dut, 4)) begin e = 1'b1; err_number++; end
        if (bad_bits(zero_ref, zero_dut, 1))     begin e = 1'b1; err_zero++;   end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    integer i, r;
    initial begin
        mode = 1'b1;
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        cyc(3);
        rst_n = 1'b1;
        cyc(35);                         // count up through several wraps
        mode = 1'b0; cyc(35);            // count down through several wraps
        mode = 1'b1; cyc(4);
        mode = 1'b0; cyc(4);
        mode = 1'b1; cyc(4);
        // direction changes at the wrap points
        for (i = 0; i < 12; i++) begin
            mode = ~mode; cyc(1 + (i % 4));
        end
        // after reset with mode = 0 (first step is 0 -> 9)
        #3 rst_n = 1'b0; mode = 1'b0;
        cyc(2);
        #2 rst_n = 1'b1;
        cyc(24);
        // reset in mid-run with mode = 1, and reset exactly when number is 9, then 0
        mode = 1'b1; cyc(9);
        #3 rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1;
        cyc(12);
        mode = 1'b0; cyc(13);
        #4 rst_n = 1'b0;                 // very short pulse between edges
        #1 rst_n = 1'b1;
        cyc(15);
        // toggle mode every cycle
        for (i = 0; i < 40; i++) begin mode = ~mode; cyc(1); end
        // random section
        for (i = 0; i < 2500; i++) begin
            r = $random(seed);
            mode = r[0] | r[1];
            if (r[17:12] == 6'd0) begin
                #3 rst_n = 1'b0;
                if (r[20]) cyc(1); else #2;
                rst_n = 1'b1;
                if (r[21]) cyc(1);
            end
            cyc(1);
        end
        cyc(5);
        $finish;
    end

    final begin
        if (err_number) $display("Hint: Output 'number' has %0d mismatching samples.", err_number);
        else            $display("Hint: Output 'number' has no mismatches.");
        if (err_zero)   $display("Hint: Output 'zero' has %0d mismatching samples.", err_zero);
        else            $display("Hint: Output 'zero' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
