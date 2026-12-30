`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [3:0] mul_a,
    output logic [3:0] mul_b
);
    initial begin

        rst_n <= 1'b0; mul_a <= 4'd0; mul_b <= 4'd0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        for (int i = 0; i < 256; i++) begin @(posedge clk); {mul_a, mul_b} <= i[7:0]; end
        repeat (300) begin @(posedge clk); mul_a <= $urandom; mul_b <= $urandom; end
        // asynchronous reset with inputs held at 0 during reset
        @(posedge clk); mul_a <= 4'd0; mul_b <= 4'd0;
        #2 rst_n = 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        @(posedge clk); mul_a <= 4'd15; mul_b <= 4'd15;
        repeat (100) begin @(posedge clk); mul_a <= $urandom; mul_b <= $urandom; end
        @(posedge clk); mul_a <= 4'd0; mul_b <= 4'd0;
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (50) begin @(posedge clk); mul_a <= $urandom; mul_b <= $urandom; end
        repeat (3) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_mul_out;
        int errortime_mul_out;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    logic [7:0] mul_out_ref;
    logic [7:0] mul_out_dut;

    wire match_mul_out = (mul_out_ref === (mul_out_ref ^ mul_out_dut ^ mul_out_ref));
    wire tb_match = match_mul_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .mul_a,
        .mul_b );

    RefModule good1 (
        .clk,
        .rst_n,
        .mul_a,
        .mul_b,
        .mul_out(mul_out_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .mul_a,
        .mul_b,
        .mul_out(mul_out_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_mul_out) begin
            if (stats1.errors_mul_out == 0) stats1.errortime_mul_out = $time;
            stats1.errors_mul_out = stats1.errors_mul_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", stats1.errors_mul_out, stats1.errortime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
