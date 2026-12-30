`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    wire  [7:0] mul_out_ref;
    wire  [7:0] mul_out_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_mul_out = 0, errt_mul_out = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref)) begin   // reference X bits = don't care
                if (err_mul_out == 0) errt_mul_out = $time;
                err_mul_out = err_mul_out + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; mul_a = 0; mul_b = 0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1; mul_a = 4'd15; mul_b = 4'd15;
        for (k = 0; k < 256; k = k + 1) begin @(negedge clk); {mul_a, mul_b} = k; end
        for (k = 0; k < 1500; k = k + 1) begin
            @(negedge clk);
            mul_a = $urandom; mul_b = $urandom;
            if (k % 300 == 299) tb_reset_pulse(1 + $urandom % 2);
        end
        repeat (4) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", err_mul_out, errt_mul_out);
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
