`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(refv));
    TopModule d(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        for (i = 0; i < 1024; i = i + 1) begin
            @(posedge clk);
            ALUOp <= i[1:0];
            Funct3 <= i[4:2];
            if (i < 512) Funct7 <= (i[2:0] == 3'd0) ? 7'b0100000 : 7'b0000000;
            else Funct7 <= $urandom;
        end
        repeat (300) begin
            @(posedge clk);
            ALUOp <= $urandom;
            Funct7 <= $urandom;
            Funct3 <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
