`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic A, B, Ci;
    logic D_ref, Co_ref, D_dut, Co_dut;
    integer errors = 0, samples = 0;

    wire [1:0] refv = {Co_ref, D_ref};
    wire [1:0] dutv = {Co_dut, D_dut};

    RefModule r(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule d(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        A = 0; B = 0; Ci = 0;
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            {A, B, Ci} <= i[2:0];
        end
        repeat (100) begin
            @(posedge clk);
            A <= $urandom; B <= $urandom; Ci <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
