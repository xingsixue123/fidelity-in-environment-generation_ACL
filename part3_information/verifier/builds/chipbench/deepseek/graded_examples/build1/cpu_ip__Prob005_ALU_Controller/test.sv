`timescale 1ns/1ps
module tb;
    reg [1:0] ALUOp;
    reg [6:0] Funct7;
    reg [2:0] Funct3;
    wire [3:0] ref_out, dut_out;
    integer errors = 0, samples = 0, a, f3, f7;

    RefModule refmod(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(ref_out));
    TopModule dut(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(dut_out));

    task check;
        begin
            samples = samples + 1;
            if (dut_out !== ref_out) begin
                if (errors < 5) $display("MISMATCH at %0t: ALUOp=%b F3=%b F7=%b ref=%h dut=%h", $time, ALUOp, Funct3, Funct7, ref_out, dut_out);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        for (a = 0; a < 4; a = a + 1)
          for (f3 = 0; f3 < 8; f3 = f3 + 1)
            for (f7 = 0; f7 < 128; f7 = f7 + 1) begin
                ALUOp = a; Funct3 = f3; Funct7 = f7; #1; check;
            end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
