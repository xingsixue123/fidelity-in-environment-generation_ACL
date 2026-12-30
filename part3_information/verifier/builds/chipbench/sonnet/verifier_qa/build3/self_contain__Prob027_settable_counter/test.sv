`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n, set;
    reg  [3:0] set_num;
    wire       zero_ref, zero_dut;
    wire [3:0] number_ref, number_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

    integer errors = 0, samples = 0, err_zero = 0, err_number = 0;
    integer seed = 32'h1badf00d;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(zero_ref, zero_dut, 1))     begin e = 1'b1; err_zero++;   end
        if (bad_bits(number_ref, number_dut, 4)) begin e = 1'b1; err_number++; end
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

    task automatic do_set(input [3:0] v);
        set = 1'b1; set_num = v; cyc(1); set = 1'b0;
    endtask

    integer i, r;
    initial begin
        set = 1'b0; set_num = 4'd0;
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        cyc(3);
        rst_n = 1'b1;
        cyc(40);                         // free running: wraps F -> 0 a couple of times
        // directed sets
        for (i = 0; i < 16; i++) begin
            do_set(i[3:0]);
            cyc(3);
        end
        do_set(4'hE); cyc(5);
        do_set(4'hF); cyc(5);
        do_set(4'h0); cyc(4);
        // set held for several cycles, with changing set_num
        set = 1'b1; set_num = 4'd5; cyc(1); set_num = 4'd0; cyc(1); set_num = 4'd9; cyc(3); set = 1'b0;
        cyc(20);
        // set on consecutive cycles with 0 (zero must stay high)
        set = 1'b1; set_num = 4'd0; cyc(4); set = 1'b0; cyc(6);
        // reset between edges, outputs must clear at once
        cyc(7);
        #3 rst_n = 1'b0;
        cyc(2);
        #2 rst_n = 1'b1;
        cyc(20);
        // set during reset must be ignored
        #3 rst_n = 1'b0; set = 1'b1; set_num = 4'd7;
        cyc(2);
        rst_n = 1'b1; set = 1'b0;
        cyc(18);
        // set asserted in the very first cycle after release
        #3 rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1; set = 1'b1; set_num = 4'd12; cyc(1); set = 1'b0;
        cyc(20);
        // very short reset pulse between edges
        #4 rst_n = 1'b0;
        #1 rst_n = 1'b1;
        cyc(20);
        // random section
        for (i = 0; i < 1500; i++) begin
            r = $random(seed);
            set = (r[3:0] < 4'd4);
            set_num = r[11:8];
            if (r[19:14] == 6'd0) begin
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
        if (err_zero)   $display("Hint: Output 'zero' has %0d mismatching samples.", err_zero);
        else            $display("Hint: Output 'zero' has no mismatches.");
        if (err_number) $display("Hint: Output 'number' has %0d mismatching samples.", err_number);
        else            $display("Hint: Output 'number' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
