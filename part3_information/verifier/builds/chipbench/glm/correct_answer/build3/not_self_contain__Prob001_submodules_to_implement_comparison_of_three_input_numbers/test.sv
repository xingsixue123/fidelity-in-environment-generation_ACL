`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic [7:0] a,
    output logic [7:0] b,
    output logic [7:0] c,
    input wire [7:0] d
);
    initial begin
        rst_n <= 0; a <= 0; b <= 0; c <= 0;
        @(posedge clk); #1 rst_n <= 1;
        repeat (1000) @(posedge clk) begin a <= $urandom; b <= $urandom; c <= $urandom; end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic [7:0] a;
     logic [7:0] b;
     logic [7:0] c;
     wire [7:0] d_ref;
     wire [7:0] d_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (d_ref === d_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut)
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
