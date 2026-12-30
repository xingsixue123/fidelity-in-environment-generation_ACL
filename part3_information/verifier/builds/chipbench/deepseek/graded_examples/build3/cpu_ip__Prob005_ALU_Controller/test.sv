`timescale 1ns/1ps
module tb;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] ref_out, dut_out;
  integer errors = 0, samples = 0;
  integer a, f3, f7i;
  reg [6:0] f7s [0:7];

  RefModule r(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(ref_out));
  TopModule d(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(dut_out));

  task automatic chk;
    begin
      samples = samples + 1;
      if (ref_out !== dut_out) begin
        if (errors < 10) $display("MISMATCH at %0t: ALUOp=%b F7=%b F3=%b ref=%b dut=%b",
                                  $time, ALUOp, Funct7, Funct3, ref_out, dut_out);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    f7s[0] = 7'b0000000; f7s[1] = 7'b0100000; f7s[2] = 7'b0000001;
    f7s[3] = 7'b0100001; f7s[4] = 7'b1111111; f7s[5] = 7'b1000000;
    f7s[6] = 7'b0010000; f7s[7] = 7'b0110000;
    for (a = 0; a < 4; a = a + 1)
      for (f3 = 0; f3 < 8; f3 = f3 + 1)
        for (f7i = 0; f7i < 8; f7i = f7i + 1) begin
          ALUOp = a[1:0]; Funct3 = f3[2:0]; Funct7 = f7s[f7i];
          #1; chk;
        end
    for (f7i = 0; f7i < 500; f7i = f7i + 1) begin
      ALUOp = $urandom; Funct3 = $urandom; Funct7 = $urandom;
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
