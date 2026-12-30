`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [31:0] SrcA, SrcB;
    logic [3:0] Operation;
    logic [31:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(refv));
    TopModule d(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (Operation != 4'b1011 && !(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        for (i = 0; i < 16; i = i + 1) begin
            @(posedge clk);
            Operation <= i[3:0];
            SrcA <= $urandom;
            SrcB <= $urandom;
        end
        repeat (600) begin
            @(posedge clk);
            Operation <= $urandom & (($urandom & 3) == 0 ? 4'b1011 : 4'b1111);
            SrcA <= $urandom;
            SrcB <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
