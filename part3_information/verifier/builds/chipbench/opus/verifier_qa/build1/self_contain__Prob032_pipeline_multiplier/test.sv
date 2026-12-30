`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_mul_out = 0;
    int errortime_mul_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    logic [7:0] mul_out_ref;
    logic [7:0] mul_out_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut) );

    wire tb_match = (mul_out_ref === (mul_out_ref ^ mul_out_dut ^ mul_out_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(mul_out_ref === (mul_out_ref ^ mul_out_dut ^ mul_out_ref))) begin
            if (errors_mul_out == 0) errortime_mul_out = $time;
            errors_mul_out++;
        end
    end

    initial begin
        rst_n <= 1'b0; mul_a <= 4'd0; mul_b <= 4'd0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        for (int i = 0; i < 256; i++) @(posedge clk) {mul_a, mul_b} <= i[7:0];
        repeat (300) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        // asynchronous reset; inputs are 0 throughout the reset
        @(posedge clk) begin mul_a <= 4'd0; mul_b <= 4'd0; end
        #3 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (300) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", errors_mul_out, errortime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
