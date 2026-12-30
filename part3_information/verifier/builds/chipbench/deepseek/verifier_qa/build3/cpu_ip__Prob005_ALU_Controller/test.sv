`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [1:0] ALUOp;
    reg [6:0] Funct7;
    reg [2:0] Funct3;
    wire [3:0] Operation_ref, Operation_dut;
    integer errors = 0, samples = 0;
    integer op, f3, f7;

    RefModule r(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule d(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (Operation_ref !== Operation_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        for (op = 0; op < 4; op = op + 1) begin
            for (f3 = 0; f3 < 8; f3 = f3 + 1) begin
                for (f7 = 0; f7 < 128; f7 = f7 + 1) begin
                    @(negedge clk);
                    ALUOp = op[1:0];
                    Funct3 = f3[2:0];
                    Funct7 = f7[6:0];
                end
            end
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
