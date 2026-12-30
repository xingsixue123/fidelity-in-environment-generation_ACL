`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input              clk,
    output logic       rst_n,
    output logic [3:0] mul_a,
    output logic [3:0] mul_b
);
    // Clock: rising edges at 5+10k, falling edges at 10k; samples at edge-1.
    // mul_a/mul_b change at posedge+2 (a new operand pair every cycle);
    // rst_n changes at posedge+{1,2,3,6,7,8}: never on a clock edge and never at a sample point.
    task automatic op(input logic [3:0] a, input logic [3:0] b);  // operands for the next rising edge
        @(posedge clk);
        #2 mul_a = a; mul_b = b;
    endtask

    // async reset pulse with no rising edge while low; call right after op() (posedge+2)
    task automatic short_reset();
        #1 rst_n = 1'b0;                          // posedge+3
        #($urandom_range(3, 5)) rst_n = 1'b1;     // posedge+6..8
    endtask
    // reset held over n rising edges (operands keep changing); call right after op()
    task automatic long_reset(input int n);
        #($urandom_range(4, 6)) rst_n = 1'b0;     // posedge+6..8
        repeat (n) begin
            @(posedge clk);
            #2 mul_a = $urandom; mul_b = $urandom;
        end
        #($urandom_range(0, 1)) rst_n = 1'b1;     // posedge+2..3
    endtask

    int i, j;
    initial begin
        rst_n = 1'b1; mul_a = 4'd0; mul_b = 4'd0;  // power-up: undefined until the first reset
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #10 mul_a = 4'd7; mul_b = 4'd9;            // operands sampled during reset must not leak out
        #10 mul_a = 4'd15; mul_b = 4'd15;
        #1  rst_n = 1'b1;           // released at t=23 (posedge+8): first edge with rst_n high is t=25
        // exhaustive: every operand pair, a new one every cycle
        for (i = 0; i < 16; i++)
            for (j = 0; j < 16; j++)
                op(i, j);
        // corner values and operands held constant for a few cycles
        op(4'd15, 4'd15); op(4'd15, 4'd15); op(4'd0, 4'd15); op(4'd15, 4'd0);
        op(4'd1, 4'd1);   op(4'd8, 4'd8);   op(4'd15, 4'd1); op(4'd1, 4'd15);
        repeat (4) op(4'd13, 4'd11);
        op(4'd0, 4'd0);
        // async reset pulse between two edges with non-zero products in flight
        op(4'd15, 4'd14);
        op(4'd12, 4'd13);
        short_reset();
        op(4'd11, 4'd10);  op(4'd9, 4'd9);  op(4'd5, 4'd6);
        // reset held over rising edges while operands keep changing
        op(4'd15, 4'd15);
        long_reset(3);
        repeat (6) op($urandom, $urandom);
        // reset right after release (back-to-back resets)
        op(4'd6, 4'd7);
        short_reset();
        op(4'd14, 4'd15);
        short_reset();
        repeat (4) op($urandom, $urandom);
        // random stream with occasional resets
        repeat (2000) begin
            op($urandom, $urandom);
            if ($urandom_range(0, 79) == 0) begin
                if ($urandom_range(0, 1)) short_reset();
                else long_reset($urandom_range(1, 3));
            end
        end
        repeat (4) op($urandom, $urandom);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_mul_out = 0, errortime_mul_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic [3:0] mul_a, mul_b;
    logic [7:0] mul_out_ref, mul_out_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref)) begin
                if (errors_mul_out == 0) errortime_mul_out = $time;
                errors_mul_out++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", errors_mul_out, errortime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
