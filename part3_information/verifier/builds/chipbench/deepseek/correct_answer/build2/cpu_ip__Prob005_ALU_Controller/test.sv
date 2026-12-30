`timescale 1ns/1ps
module tb;

  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] Operation_ref, Operation_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({Operation_ref} !== {Operation_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {Operation_ref}, {Operation_dut});
      end
    end
  endtask

  RefModule ref_module (
      .ALUOp(ALUOp),
      .Funct7(Funct7),
      .Funct3(Funct3),
      .Operation(Operation_ref)
  );
  TopModule dut (
      .ALUOp(ALUOp),
      .Funct7(Funct7),
      .Funct3(Funct3),
      .Operation(Operation_dut)
  );

  initial begin
    ALUOp = 0;
    Funct7 = 0;
    Funct3 = 0;
    begin : stim_blk
      integer a, f3, f7;
      for (a = 0; a < 4; a = a + 1) begin
        ALUOp = a[1:0];
        for (f3 = 0; f3 < 8; f3 = f3 + 1) begin
          Funct3 = f3[2:0];
          for (f7 = 0; f7 < 128; f7 = f7 + 1) begin
            Funct7 = f7[6:0];
            #1; check;
          end
        end
      end
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
