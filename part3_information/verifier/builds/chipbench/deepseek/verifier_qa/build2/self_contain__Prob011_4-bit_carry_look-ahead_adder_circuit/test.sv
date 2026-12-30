`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [3:0] A_in, B_in;
    logic C_1;
    logic [3:0] S_ref, S_dut;
    logic CO_ref, CO_dut;
    integer errors = 0, samples = 0;

    wire [4:0] refv = {CO_ref, S_ref};
    wire [4:0] dutv = {CO_dut, S_dut};

    RefModule r(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule d(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        for (i = 0; i < 512; i = i + 1) begin
            @(posedge clk);
            A_in <= i[3:0];
            B_in <= i[7:4];
            C_1  <= i[8];
        end
        repeat (300) begin
            @(posedge clk);
            A_in <= $urandom;
            B_in <= $urandom;
            C_1  <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
