`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic [3:0] mul_a,
    output logic [3:0] mul_b,
    input wire [7:0] mul_out
);
    initial begin
        rst_n <= 0; mul_a <= 0; mul_b <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (500) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic [3:0] mul_a;
     logic [3:0] mul_b;
     wire [7:0] mul_out_ref;
     wire [7:0] mul_out_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (mul_out_ref === mul_out_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut)
    );

    always @(posedge clk, negedge clk, negedge rst_n) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
