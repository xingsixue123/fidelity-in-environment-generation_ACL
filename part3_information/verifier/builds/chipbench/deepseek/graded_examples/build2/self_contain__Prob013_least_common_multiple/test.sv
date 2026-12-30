`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, vld_in,
    output logic [7:0] A, B
);
    integer k;
    initial begin
        rst_n = 0; vld_in = 0; A = 0; B = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // Directed edge cases
        @(posedge clk); vld_in <= 1; A <= 8'd0;  B <= 8'd0;
        @(posedge clk); vld_in <= 0; repeat (300) @(posedge clk);
        @(posedge clk); vld_in <= 1; A <= 8'd255; B <= 8'd1;
        @(posedge clk); vld_in <= 0; repeat (300) @(posedge clk);
        @(posedge clk); vld_in <= 1; A <= 8'd17; B <= 8'd17;
        @(posedge clk); vld_in <= 0; repeat (300) @(posedge clk);
        for (k = 0; k < 12; k = k + 1) begin
            @(posedge clk); vld_in <= 1; A <= $urandom; B <= $urandom;
            @(posedge clk); vld_in <= 0; repeat (300) @(posedge clk);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, vld_in;
    logic [7:0] A, B;
    logic [15:0] lcm_r, lcm_d;
    logic [7:0] gcd_r, gcd_d;
    logic vo_r, vo_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .vld_in(vld_in), .A(A), .B(B));
    RefModule #(.DATA_W(8)) r(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                              .lcm_out(lcm_r), .mcd_out(gcd_r), .vld_out(vo_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                .lcm_out(lcm_d), .mcd_out(gcd_d), .vld_out(vo_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({lcm_r, gcd_r, vo_r} !== {lcm_d, gcd_d, vo_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
